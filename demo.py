"""Generate a small, entirely fictional offline demo."""
import webbrowser

from rotkoll import analyze, parse, save

DEMO = """0 HEAD
1 CHAR UTF-8
0 @I1@ INDI
1 NAME Alfa /Exempel/
1 BIRT
2 DATE 12 MAY 1801
2 PLAC Testbyn
2 SOUR @S1@
1 DEAT Y
0 @I2@ INDI
1 NAME Beta /Exempel/
1 DEAT Y
0 @I3@ INDI
1 NAME Gamma /Exempel/
1 BIRT
2 DATE 1830
1 FAMC @F1@
0 @I4@ INDI
1 NAME Gamma /Exempel/
1 BIRT
2 DATE ABT 1830
0 @F1@ FAM
1 HUSB @I1@
1 WIFE @I2@
1 CHIL @I3@
0 @S1@ SOUR
1 TITL Testbyns fiktiva födelsebok
0 TRLR"""

if __name__ == "__main__":
    page = save(analyze(parse(DEMO)), analyze(parse(DEMO.replace("1830", "1831", 1))))
    print(page)
    webbrowser.open(page.as_uri())
