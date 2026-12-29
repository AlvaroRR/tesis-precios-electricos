# Inventario de `Modelo PNP light 2027-01.xlsx`

## Hojas

| Hoja | Dimensión | Celdas con valor | Celdas con fórmula | Depende de |
|---|---|---|---|---|
| 1. Ref | A1:I19 | 34 | 1 | — |
| 2. Indices | A1:P216 | 3049 | 176 | — |
| 3. PNCP | A1:G53 | 369 | 2 | 1. Ref |
| 4. FM Licitacion | A1:D273 | 1092 | 0 | — |
| 5. FR | A1:H4834 | 19360 | 0 | — |
| 6. PD | A1:AX2683 | 131465 | 2685 | 5. FR |
| 7. Resumen PD | A1:AP169 | 7095 | 3 | 6. PD |
| 8. CS | A1:H7 | 55 | 1 | — |
| 9. Contratos | A1:AN4231 | 169091 | 2 | — |
| 10. Index PNLP | A1:AP90 | 3269 | 113 | 1. Ref, 2. Indices, 8. CS |
| 11. Index CET | A1:N182 | 2544 | 4 | 1. Ref, 2. Indices |
| 12. SSMM | A1:F4 | 22 | 2 | 1. Ref |
| 13. DC | A1:AV16484 | 791172 | 20 | 1. Ref, 10. Index PNLP, 11. Index CET, 3. PNCP, 4. FM Licitacion, 7. Resumen PD, 9. Contratos |
| 14. DC Otros | A1:AF35 | 983 | 14 | 1. Ref, 11. Index CET, 12. SSMM, 13. DC, 3. PNCP, 6. PD, 7. Resumen PD |
| 15. PNP | A1:X34 | 613 | 31 | 1. Ref, 13. DC, 14. DC Otros, 16. CUE |
| 16. CUE | A1:G32 | 177 | 33 | 1. Ref, 6. PD |
| 17. Zonas Lx | A1:M42 | 176 | 8 | 15. PNP, 6. PD |
| 18. PNP STx | A1:O42 | 619 | 11 | 1. Ref, 15. PNP, 16. CUE, 17. Zonas Lx, 5. FR |

## Nombres definidos

- `barras_fr` → `_xlfn.UNIQUE('5. FR'!$G$2:$G$4834)`
- `bases_licitacion` → `'13. DC'!$B$3:$B$16484`
- `bloque` → `'13. DC'!$H$3:$H$16484`
- `contrato` → `'13. DC'!$A$3:$A$16484`
- `decreto_pncp` → `'13. DC'!$C$3:$C$16484`
- `dx` → `'13. DC'!$I$3:$I$16484`
- `dx_despacho` → `'13. DC'!$K$3:$K$16484`
- `dx_grupo` → `'13. DC'!$J$3:$J$16484`
- `gx` → `'13. DC'!$M$3:$M$16484`
- `IQ_CH` → `110000`
- `IQ_CQ` → `5000`
- `IQ_CY` → `10000`
- `IQ_DAILY` → `500000`
- `IQ_DNTM` → `700000`
- `IQ_FH` → `100000`
- `IQ_FQ` → `500`
- `IQ_FWD_CY` → `10001`
- `IQ_FWD_CY1` → `10002`
- `IQ_FWD_CY2` → `10003`
- `IQ_FWD_FY` → `1001`
- `IQ_FWD_FY1` → `1002`
- `IQ_FWD_FY2` → `1003`
- `IQ_FWD_Q` → `501`
- `IQ_FWD_Q1` → `502`
- `IQ_FWD_Q2` → `503`
- `IQ_FY` → `1000`
- `IQ_LATESTK` → `1000`
- `IQ_LATESTQ` → `500`
- `IQ_LTM` → `2000`
- `IQ_LTMMONTH` → `120000`
- `IQ_MONTH` → `15000`
- `IQ_MTD` → `800000`
- `IQ_NAMES_REVISION_DATE_` → `"09/20/2012 13:58:03"`
- `IQ_NTM` → `6000`
- `IQ_QTD` → `750000`
- `IQ_TODAY` → `0`
- `IQ_WEEK` → `50000`
- `IQ_YTD` → `3000`
- `IQ_YTDMONTH` → `130000`
- `licitacion` → `'13. DC'!$E$3:$E$16484`
- `pd` → `'6. PD'!$D$2:$H$2557`
- `punto_compra` → `'13. DC'!$N$3:$N$16484`
- `punto_oferta` → `'13. DC'!$L$3:$L$16484`
- `tipo_bloque` → `'13. DC'!$G$3:$G$16484`

## Detalle de fórmulas por hoja

### Hoja `1. Ref`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | B4 | `=YEAR(B#)` |

### Hoja `2. Indices`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 66 | M194 | `=ROUND(AVERAGE(G#:G#),3)` |
| 44 | I194 | `=ROUND(AVERAGE(E#:E#),2)` |
| 22 | H194 | `=ROUND(AVERAGE(B#:B#),2)` |
| 22 | K194 | `=ROUND(AVERAGE(F#:F#),2)` |
| 22 | L194 | `=ROUND(AVERAGE(D#:D#),2)` |

### Hoja `3. PNCP`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | B2 | `=ROUND(D#:D#/'1. Ref'!B#, 2)` |
| 1 | C2 | `=ROUND(E#:E#*1000/'1. Ref'!B#, 3)` |

### Hoja `6. PD`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 2682 | AX2 | `=SUM(I#:AW#)` |
| 1 | I1 | `=TRANSPOSE(_xlfn.UNIQUE(barras_fr))` |
| 1 | A2 | `=D#:D#&"_"&G#:G#` |
| 1 | I2 | `=$H#:$H#*SUMIFS('5. FR'!$H:$H, '5. FR'!$E:$E, $E#:$E#, '5. FR'!$G:$G,_xlfn.ANCHORARRAY( I$#))*_xlfn.XLOOKUP($F#:$F#, '5. FR'!$A$#:$A$#,'5. FR'!$B$#:$B$#)` |

### Hoja `7. Resumen PD`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | B1 | `=_xlfn.ANCHORARRAY('6. PD'!I#)` |
| 1 | A2 | `=_xlfn.UNIQUE(_xlfn.ANCHORARRAY('6. PD'!A#))` |
| 1 | B2 | `=MMULT(MMULT(IF(_xlfn.ANCHORARRAY(A#) = TRANSPOSE(_xlfn.ANCHORARRAY('6. PD'!A#)), 1, 0),_xlfn.ANCHORARRAY( '6. PD'!I#)), IF(TRANSPOSE('6. PD'!$I$#:$AW$#) =_xlfn.ANCHORARRAY( B#), 1, 0))` |

### Hoja `8. CS`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | H2 | `=B#:B#+C#:C#+D#:D#+E#:E#+F#:F#+G#:G#` |

### Hoja `9. Contratos`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | A3 | `=F#:F#&"_"&H#:H#&"_"&G#:G#&"_"&J#:J#&"_"&N#:N#` |
| 1 | B3 | `=A#:A#&"_"&M#:M#` |

### Hoja `10. Index PNLP`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 88 | AH2 | `=IFERROR(P#*AB#/V#,0)+IFERROR(Q#*AC#/W#,0)+IFERROR(R#*AD#/X#,0)+IFERROR(S#*AE#/Y#,0)+IFERROR(T#*AF#/Z#,0)` |
| 10 | AJ80 | `=AVERAGE(_xlfn.ANCHORARRAY('8. CS'!H$#))` |
| 1 | AB2 | `=_xlfn.MAP(D$#:D$#, J$#:J$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE('1. Ref'!$B$#,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |
| 1 | AC2 | `=_xlfn.MAP(E$#:E$#, K$#:K$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE('1. Ref'!$B$#,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |
| 1 | AD2 | `=_xlfn.MAP(F$#:F$#, L$#:L$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE('1. Ref'!$B$#,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |
| 1 | AE2 | `=_xlfn.MAP(G$#:G$#, M$#:M$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE('1. Ref'!$B$#,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |
| 1 | AF2 | `=_xlfn.MAP(H$#:H$#, N$#:N$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE('1. Ref'!$B$#,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |
| 1 | AG2 | `=_xlfn.MAP(I$#:I$#, O$#:O$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE('1. Ref'!$B$#,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |

### Hoja `11. Index CET`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | A2 | `=B#:B#&"_"&C#:C#&"_"&D#:D#&"_"&E#:E#&"_"&F#:F#` |
| 1 | L2 | `=_xlfn.MAP(I$#:I$#,J$#:J$#,K$#:K$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago,_xlpm.fecha_base, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE(_xlpm.fecha_base,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |
| 1 | M2 | `=_xlfn.MAP(I$#:I$#,J$#:J$#, _xlfn.LAMBDA(_xlpm.indexador,_xlpm.rezago, SUMPRODUCT(('2. Indices'!$A$#:$A$#=EDATE('1. Ref'!$B$#,-_xlpm.rezago))*('2. Indices'!$B$#:$O$#=_xlpm.indexador)*('2. Indices'!$B$#:$O$#))))` |
| 1 | N2 | `=H#:H#*_xlfn.ANCHORARRAY(M#)/_xlfn.ANCHORARRAY(L#)` |

### Hoja `12. SSMM`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | E2 | `=C#:C#*1000/'1. Ref'!$B$#` |
| 1 | F2 | `=D#:D#/'1. Ref'!$B$#` |

### Hoja `13. DC`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 3 | AE2 | `=_xlfn.ANCHORARRAY($Y#)` |
| 1 | Y2 | `=EDATE('1. Ref'!$B$#, _xlfn.SEQUENCE(1,6,0,1))` |
| 1 | A3 | `=licitacion &"_"& bloque &"_"& tipo_bloque &"_"& dx &"_"& gx` |
| 1 | F3 | `=IF((RIGHT(bases_licitacion,4)<"2013")*(COUNTIFS('9. Contratos'!B:B, contrato &"_"& punto_compra)>0)*(COUNTIFS('4. FM Licitacion'!A:A, decreto_pncp, '4. FM Licitacion'!B:B, punto_compra)>0), "licitacion", "pncp")` |
| 1 | O3 | `=SUMIFS(INDEX('9. Contratos'!$P:$AN, , MATCH('1. Ref'!$B$#, '9. Contratos'!$P$#:$AN$#, 0)), '9. Contratos'!$A:$A, contrato, '9. Contratos'!$O:$O, 0)` |
| 1 | P3 | `=SUMIFS(_xlfn.ANCHORARRAY('11. Index CET'!N#),_xlfn.ANCHORARRAY( '11. Index CET'!A#), licitacion &"_"& bloque &"_"& dx &"_"& punto_oferta &"_"& gx)` |
| 1 | Q3 | `=SUMIFS('10. Index PNLP'!AK:AK, '10. Index PNLP'!$A:$A, licitacion &"_"& gx &"_"& bloque)` |
| 1 | R3 | `=SUMIFS('10. Index PNLP'!AL:AL, '10. Index PNLP'!$A:$A, licitacion &"_"& gx &"_"& bloque)` |

### Hoja `14. DC Otros`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 3 | O2 | `=_xlfn.ANCHORARRAY($I#)` |
| 1 | I2 | `=EDATE('1. Ref'!$B$#, _xlfn.SEQUENCE(1,6,0,1))` |
| 1 | G3 | `=_xlfn.MAP(B#:B#, F#:F#, _xlfn.LAMBDA(_xlpm.dx_origen,_xlpm.barra, SUM((dx=_xlpm.dx_origen)*(punto_compra=_xlpm.barra)*_xlfn.ANCHORARRAY('13. DC'!AK#))/SUM((dx=_xlpm.dx_origen)*(punto_compra=_xlpm.barra)*_xlfn.ANCHORARRAY('13. DC'!$AE#))))` |
| 1 | H3 | `=_xlfn.MAP(B#:B#, F#:F#, _xlfn.LAMBDA(_xlpm.dx_origen,_xlpm.barra, SUM((dx=_xlpm.dx_origen)*(punto_compra=_xlpm.barra)*_xlfn.ANCHORARRAY('13. DC'!AQ#))/SUM((dx=_xlpm.dx_origen)*(punto_compra=_xlpm.barra)*_xlfn.ANCHORARRAY('13. DC'!AE#))))/1000` |
| 1 | I3 | `=IFERROR(INDEX(_xlfn.ANCHORARRAY('7. Resumen PD'!$B#), MATCH(C#:C# & "_" &_xlfn.ANCHORARRAY( I#),_xlfn.ANCHORARRAY( '7. Resumen PD'!$A#), 0), MATCH(F#:F#,_xlfn.ANCHORARRAY( '7. Resumen PD'!$B#), 0)),0)` |
| 1 | O3 | `=I#:N#` |
| 1 | U3 | `=_xlfn.ANCHORARRAY(O#)*$G#:$G#` |
| 1 | AA3 | `=_xlfn.ANCHORARRAY(O#)*$H#:$H#*1000` |

### Hoja `15. PNP`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | C2 | `=_xlfn.MAP($B$#:$B$#, _xlfn.LAMBDA(_xlpm.Dx, SUMPRODUCT((dx_despacho=_xlpm.Dx)*(_xlfn.ANCHORARRAY('13. DC'!AE#))) + SUMPRODUCT(('14. DC Otros'!$C$#:$C$#=_xlpm.Dx)*(_xlfn.ANCHORARRAY('14. DC Otros'!O#)))))` |
| 1 | D2 | `=_xlfn.MAP($B$#:$B$#, _xlfn.LAMBDA(_xlpm.Dx, SUMPRODUCT((dx_despacho=_xlpm.Dx)*(_xlfn.ANCHORARRAY('13. DC'!AK#))) + SUMPRODUCT(('14. DC Otros'!$C$#:$C$#=_xlpm.Dx)*(_xlfn.ANCHORARRAY('14. DC Otros'!U#)))))` |
| 1 | E2 | `=_xlfn.MAP($B$#:$B$#, _xlfn.LAMBDA(_xlpm.Dx, SUMPRODUCT((dx_despacho=_xlpm.Dx)*(_xlfn.ANCHORARRAY('13. DC'!AQ#))) + SUMPRODUCT(('14. DC Otros'!$C$#:$C$#=_xlpm.Dx)*(_xlfn.ANCHORARRAY('14. DC Otros'!AA#)))))` |
| 1 | F2 | `=_xlfn.ANCHORARRAY(D#)/_xlfn.ANCHORARRAY(C#)` |
| 1 | G2 | `=_xlfn.ANCHORARRAY(E#)/_xlfn.ANCHORARRAY($C#)/1000` |
| 1 | H2 | `=IF(_xlfn.ANCHORARRAY(F#)>1.05*$F$#, "Ajuste", IF((B#:B#="edelaysén")+(B#:B#="edelmag"), "Se mantiene", "Recargo"))` |
| 1 | I2 | `=IF(_xlfn.ANCHORARRAY(H#)="Ajuste",_xlfn.ANCHORARRAY( F#)-1.05*$F$#, 0)` |
| 1 | J2 | `=(_xlfn.ANCHORARRAY(H#)="Recargo")*(F$#*1.05-_xlfn.ANCHORARRAY(F#))` |

### Hoja `16. CUE`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 17 | F2 | `=SUMIFS('6. PD'!AX:AX,'6. PD'!G:G,">="&'1. Ref'!$B$#,'6. PD'!G:G,"<"&EDATE('1. Ref'!$B$#,6))*1000` |
| 12 | F19 | `=SUMIFS('6. PD'!H:H, '6. PD'!D:D, B#, '6. PD'!F:F, "ssmm", '6. PD'!G:G,">="&'1. Ref'!$B$#,'6. PD'!G:G,"<"&EDATE('1. Ref'!$B$#,6))*1000` |
| 2 | G23 | `=IFERROR(ROUND(E#:E#/F#:F#,3), 0)` |
| 1 | G2 | `=IFERROR(E#:E#/F#:F#, 0)` |
| 1 | G19 | `=IFERROR(ROUND(E#:E#/F#:F#, 3), 0)` |

### Hoja `17. Zonas Lx`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | F2 | `=SUMIFS('6. PD'!$AX:$AX, '6. PD'!$C:$C, $D#:$D#, '6. PD'!$F:$F, $E#:$E#)` |
| 1 | G2 | `=_xlfn.LET(_xlpm.cols, ISNUMBER(MATCH('6. PD'!$I$#:$AW$#, _xlfn._xlws.FILTER($B$#:$B$#, $A$#:$A$#=G$#), 0)), _xlfn.MAP($D$#:$D$#, $E$#:$E$#, $F$#:$F$#, _xlfn.LAMBDA(_xlpm.dx,_xlpm.stx,_xlpm.demanda, SUMPRODUCT(('6. PD'!$C$#:$C$#=_xlpm.dx)*('6. PD'!$F$#:$F$#=_xlpm.stx)*_xlpm.cols*'6. PD'!$I$#:$AW$#)/_xlpm.demanda)))` |
| 1 | H2 | `=_xlfn.LET(_xlpm.cols, ISNUMBER(MATCH('6. PD'!$I$#:$AW$#, _xlfn._xlws.FILTER($B$#:$B$#, $A$#:$A$#=H$#), 0)), _xlfn.MAP($D$#:$D$#, $E$#:$E$#, $F$#:$F$#, _xlfn.LAMBDA(_xlpm.dx,_xlpm.stx,_xlpm.demanda, SUMPRODUCT(('6. PD'!$C$#:$C$#=_xlpm.dx)*('6. PD'!$F$#:$F$#=_xlpm.stx)*_xlpm.cols*'6. PD'!$I$#:$AW$#)/_xlpm.demanda)))` |
| 1 | I2 | `=_xlfn.LET(_xlpm.cols, ISNUMBER(MATCH('6. PD'!$I$#:$AW$#, _xlfn._xlws.FILTER($B$#:$B$#, $A$#:$A$#=I$#), 0)), _xlfn.MAP($D$#:$D$#, $E$#:$E$#, $F$#:$F$#, _xlfn.LAMBDA(_xlpm.dx,_xlpm.stx,_xlpm.demanda, SUMPRODUCT(('6. PD'!$C$#:$C$#=_xlpm.dx)*('6. PD'!$F$#:$F$#=_xlpm.stx)*_xlpm.cols*'6. PD'!$I$#:$AW$#)/_xlpm.demanda)))` |
| 1 | J2 | `=MMULT($G$#:$I$#, _xlfn.XLOOKUP(_xlfn.TOCOL($G$#:$I$#), '15. PNP'!$B$#:$B$#, '15. PNP'!$R$#:$R$#))` |
| 1 | K2 | `=MMULT($G$#:$I$#, _xlfn.XLOOKUP(_xlfn.TOCOL($G$#:$I$#), '15. PNP'!$B$#:$B$#, '15. PNP'!$S$#:$S$#))` |
| 1 | L2 | `=MMULT($G$#:$I$#, _xlfn.XLOOKUP(_xlfn.TOCOL($G$#:$I$#), '15. PNP'!$B$#:$B$#, '15. PNP'!$U$#:$U$#))` |
| 1 | M2 | `=MMULT($G$#:$I$#, _xlfn.XLOOKUP(_xlfn.TOCOL($G$#:$I$#), '15. PNP'!$B$#:$B$#, '15. PNP'!$P$#:$P$#))` |

### Hoja `18. PNP STx`: fórmulas más frecuentes

| Veces | Ejemplo (celda) | Patrón |
|---|---|---|
| 1 | E2 | `=IFERROR(_xlfn.XLOOKUP(C#:C#, '15. PNP'!B#:B#,_xlfn.ANCHORARRAY( '15. PNP'!R#)), SUMIFS('17. Zonas Lx'!$J$#:$J$#, '17. Zonas Lx'!$D$#:$D$#, C#:C#, '17. Zonas Lx'!$E$#:$E$#, D#:D#))` |
| 1 | F2 | `=IFERROR(_xlfn.XLOOKUP(C#:C#, '15. PNP'!B#:B#,_xlfn.ANCHORARRAY( '15. PNP'!S#)), SUMIFS('17. Zonas Lx'!$K$#:$K$#, '17. Zonas Lx'!$D$#:$D$#, C#:C#, '17. Zonas Lx'!$E$#:$E$#, D#:D#))` |
| 1 | G2 | `=IF(A#:A#="sen", IFERROR(_xlfn.XLOOKUP(C#:C#, '15. PNP'!B#:B#,_xlfn.ANCHORARRAY( '15. PNP'!U#)), SUMIFS('17. Zonas Lx'!$L$#:$L$#, '17. Zonas Lx'!$D$#:$D$#, C#:C#, '17. Zonas Lx'!$E$#:$E$#, D#:D#)), ROUND(ROUND(_xlfn.XLOOKUP(C#:C#, '15. PNP'!B#:B#,_xlfn.ANCHORARRAY( '15. PNP'!L#)) + SUMIFS('16. CUE'!G:G, '16. CUE'!B:B, C#:C#)/'1. Ref'!$B$#*1000, 3)*'1. Ref'!$B$#/1000, 3))` |
| 1 | H2 | `=IFERROR(_xlfn.XLOOKUP(C#:C#, '15. PNP'!B#:B#,_xlfn.ANCHORARRAY( '15. PNP'!P#)), SUMIFS('17. Zonas Lx'!$M$#:$M$#, '17. Zonas Lx'!$D$#:$D$#, C#:C#, '17. Zonas Lx'!$E$#:$E$#, D#:D#))` |
| 1 | I2 | `=_xlfn.XLOOKUP($D#:$D#, '5. FR'!$A$#:$A$#,'5. FR'!B$#:B$#)` |
| 1 | J2 | `=_xlfn.XLOOKUP($D#:$D#, '5. FR'!$A$#:$A$#,'5. FR'!C$#:C$#)` |
| 1 | K2 | `=ROUND(_xlfn.ANCHORARRAY(E#)*_xlfn.ANCHORARRAY($I#),3)` |
| 1 | L2 | `=ROUND(_xlfn.ANCHORARRAY(F#)*_xlfn.ANCHORARRAY($I#),3)` |

## Macros VBA

- Archivo .xlsx: no puede contener macros.