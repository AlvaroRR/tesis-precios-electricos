"""
Redes neuronales profundas para pronosticar el CMg: LSTM, GRU y CNN 1D (PyTorch).

Las tres redes reciben lo mismo:
  - una SECUENCIA con los últimos L días de CMg (y_{t-L+1}, ..., y_t), que la
    capa recurrente (LSTM/GRU) o convolucional (CNN) recorre en orden temporal;
  - un VECTOR de variables exógenas del día a pronosticar (calendario, índices
    de combustibles, CMg del año anterior), que se junta al final.

    secuencia ──► [LSTM | GRU | CNN 1D] ──► h (16 valores) ─┐
                                                          ├─► capa densa (16, ReLU) ──► ŷ_{t+h}
    exógenas  ────────────────────────────────────────────┘

Se usan redes chicas (16 neuronas) porque con 2 años de entrenamiento hay
~700 días: una red grande memoriza en vez de aprender. Para no sobreajustar:
  - parada temprana: el 20 % FINAL (cronológico) del entrenamiento se usa como
    validación y se guarda la época con menor error de validación;
  - regularización L2 (weight decay);
  - se promedian varias semillas (reduce la varianza entre corridas).

La clase tiene la misma interfaz que scikit-learn (fit / predict) para tratar
estas redes igual que Ridge y la MLP en entrenar_cmg.py.
"""

import numpy as np
import torch
import torch.nn as nn

SEMILLA = 42


class _Red(nn.Module):
    """Red con un bloque secuencial (LSTM, GRU o CNN 1D) + cabeza densa."""

    def __init__(self, tipo: str, largo: int, n_exogenas: int, neuronas: int = 16):
        super().__init__()
        self.tipo = tipo
        if tipo == "LSTM":
            self.bloque = nn.LSTM(input_size=1, hidden_size=neuronas, batch_first=True)
            salida_bloque = neuronas
        elif tipo == "GRU":
            self.bloque = nn.GRU(input_size=1, hidden_size=neuronas, batch_first=True)
            salida_bloque = neuronas
        elif tipo == "CNN":
            # Dos convoluciones de ancho 3: cada filtro detecta patrones de 3 días
            # (subidas, bajadas, fines de semana) a lo largo de la ventana.
            self.bloque = nn.Sequential(
                nn.Conv1d(1, neuronas, kernel_size=3), nn.ReLU(),
                nn.Conv1d(neuronas, neuronas, kernel_size=3), nn.ReLU(),
                nn.Flatten(),
                nn.Linear(neuronas * (largo - 4), neuronas), nn.ReLU(),
            )
            salida_bloque = neuronas
        else:
            raise ValueError(f"tipo de red desconocido: {tipo}")
        self.cabeza = nn.Sequential(
            nn.Linear(salida_bloque + n_exogenas, neuronas), nn.ReLU(),
            nn.Linear(neuronas, 1),
        )

    def forward(self, secuencia, exogenas):
        # secuencia: (n, L, 1)   exogenas: (n, k)
        if self.tipo == "CNN":
            h = self.bloque(secuencia.transpose(1, 2))   # Conv1d espera (n, canales, L)
        else:
            salida, _ = self.bloque(secuencia)           # (n, L, neuronas)
            h = salida[:, -1, :]                         # estado del último día
        return self.cabeza(torch.cat([h, exogenas], dim=1)).squeeze(-1)


class PronosticadorProfundo:
    """LSTM, GRU o CNN 1D con interfaz fit/predict.

    X debe traer primero las L columnas de la secuencia, ordenadas del día más
    antiguo al más reciente, y después las columnas exógenas.
    """

    def __init__(self, tipo: str, largo: int, neuronas: int = 16, epocas_max: int = 400,
                 paciencia: int = 30, tasa_aprendizaje: float = 0.005,
                 decaimiento: float = 1e-4, n_semillas: int = 3):
        self.tipo = tipo
        self.largo = largo
        self.neuronas = neuronas
        self.epocas_max = epocas_max
        self.paciencia = paciencia
        self.tasa_aprendizaje = tasa_aprendizaje
        self.decaimiento = decaimiento
        self.n_semillas = n_semillas

    def _tensores(self, X):
        X = np.asarray(X, dtype=np.float32)
        sec = (X[:, :self.largo] - self.media_y) / self.desv_y        # misma escala que el CMg
        exo = (X[:, self.largo:] - self.media_exo) / self.desv_exo
        return (torch.from_numpy(sec).unsqueeze(-1),
                torch.from_numpy(exo.astype(np.float32)))

    def fit(self, X, y):
        torch.set_num_threads(1)  # resultados reproducibles
        X = np.asarray(X, dtype=np.float32)
        y = np.asarray(y, dtype=np.float32)
        # Estandarización con estadísticos SOLO del entrenamiento (sin fuga de datos)
        self.media_y, self.desv_y = float(y.mean()), float(y.std())
        if self.desv_y < 1e-6:
            self.desv_y = 1.0
        self.media_exo = X[:, self.largo:].mean(axis=0)
        # Si una variable es constante en el entrenamiento (p. ej. el CMg del año anterior
        # vale 0 todo 2022 en algunas barras), su desviación es 0 y al dividir los datos de
        # prueba se disparan (pronósticos de 10^8). Igual que StandardScaler: se usa 1.
        desv = X[:, self.largo:].std(axis=0)
        self.desv_exo = np.where(desv < 1e-6, 1.0, desv)
        sec, exo = self._tensores(X)
        obj = torch.from_numpy((y - self.media_y) / self.desv_y)

        n_val = max(int(0.2 * len(obj)), 1)
        ent = (sec[:-n_val], exo[:-n_val], obj[:-n_val])
        val = (sec[-n_val:], exo[-n_val:], obj[-n_val:])

        self.redes = []
        for s in range(self.n_semillas):
            torch.manual_seed(SEMILLA + s)
            red = _Red(self.tipo, self.largo, exo.shape[1], self.neuronas)
            opt = torch.optim.Adam(red.parameters(), lr=self.tasa_aprendizaje,
                                   weight_decay=self.decaimiento)
            perdida = nn.MSELoss()
            mejor, mejor_estado, sin_mejora = np.inf, None, 0
            for _ in range(self.epocas_max):
                red.train()
                # Mini-lotes de 64 días en orden aleatorio (solo dentro del entrenamiento)
                orden = torch.randperm(len(ent[2]))
                for i in range(0, len(orden), 64):
                    idx = orden[i:i + 64]
                    opt.zero_grad()
                    error = perdida(red(ent[0][idx], ent[1][idx]), ent[2][idx])
                    error.backward()
                    opt.step()
                red.eval()
                with torch.no_grad():
                    error_val = perdida(red(val[0], val[1]), val[2]).item()
                if error_val < mejor - 1e-6:
                    mejor, sin_mejora = error_val, 0
                    mejor_estado = {k: v.clone() for k, v in red.state_dict().items()}
                else:
                    sin_mejora += 1
                    if sin_mejora >= self.paciencia:
                        break
            red.load_state_dict(mejor_estado)
            red.eval()
            self.redes.append(red)
        return self

    def predict(self, X):
        sec, exo = self._tensores(X)
        with torch.no_grad():
            preds = [red(sec, exo).numpy() for red in self.redes]
        return np.mean(preds, axis=0) * self.desv_y + self.media_y
