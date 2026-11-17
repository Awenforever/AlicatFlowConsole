import sys
sys.path.insert(0, r"E:\__VIVE__\Documents\deepseek-harness\default-workspace\alicat-flow-console")
from alicat_console.protocol import parse_data_table, data_table_unit

B = [
 "B D00 ID_ NAME______________________ TYPE_______ WIDTH NOTES___________________",
 "B D01 700 Unit ID                    string          1",
 "B D02 002 Abs Press                  s decimal     7/2 010 02 PSIA",
 "B D03 003 Flow Temp                  s decimal     7/2 002 02 CTEMP",
 "B D04 004 Volu Flow                  s decimal     7/2 012 02 CCM",
 "B D05 005 Mass Flow                  s decimal     7/2 012 02 SCCM",
 "B D06 037 Mass Flow Setpt            s decimal     7/2 012 02 SCCM",
 "B D07 009 Mass Total 1               s decimal     9/1 006 02 Scm3",
 "B D08 703 Gas                        string          6",
]
A = [
 "A D00  NAME_______ TYPE____ MinVAL_ MaxVAL_ UNITS__ ",
 "A D01  Identifier  char           A       Z       _ ",
 "A D02  Pressure    signed   +000.00 +160.00    PSIA ",
 "A D03  Temperature signed   -010.00 +050.00       C ",
 "A D04  Volumetric  signed   +00.000 +02.000     LPM ",
 "A D05  Mass        signed   +00.000 +02.000    SLPM ",
 "A D06  SetPoint    unsigned  00.000  02.000    SLPM ",
 "A D07  Gas         string       Air     P-5       _ ",
]

for name, rows in (("B 10v23", B), ("A GP07", A)):
    table = parse_data_table(rows)
    print(name, "->", {k: v["unit"] for k, v in table.items()})
    print("   mass unit:", repr(data_table_unit(rows, "mass")))
    print("   pressure unit:", repr(data_table_unit(rows, "pressure") or data_table_unit(rows, "abs")))