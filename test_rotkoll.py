import unittest
from rotkoll import parse, analyze, render, compare, save, read_gedcom

SAMPLE = """0 @I1@ INDI
1 NAME Demo /Test/
1 BIRT
2 DATE 1 JAN 1900
2 SOUR @S1@
0 @S1@ SOUR
1 TITL Testkälla
0 @I2@ INDI
1 NAME demo /TEST/
1 BIRT
2 DATE ABT 1900
0 @I3@ INDI
1 NAME <script> /Exempel/
0 @F1@ FAM
1 WIFE @I3@
1 CHIL @I1@
0 TRLR"""


class Review(unittest.TestCase):
    def test_review(self):
        page = render(analyze(parse(SAMPLE)))
        self.assertIn("Möjliga dubbletter<strong>2", page)
        self.assertEqual(page.count("&lt;script&gt; Exempel"), 2)
        self.assertIn("@S1@", page)
        self.assertNotIn("<script> Exempel", page)

    def test_invalid(self):
        for data in ("0 HEAD", SAMPLE + "\n0 @I1@ INDI", "0 @I@ INDI\n3 NAME Bad"):
            with self.assertRaises(ValueError):
                parse(data)

    def test_comparison(self):
        old = analyze(parse(SAMPLE))
        new = analyze(parse(SAMPLE.replace("1900", "1901", 1)
                            .replace("demo /TEST/", "Other").replace("@I3@", "@I4@")))
        changes, missing = compare(new, old)
        self.assertEqual(changes, {"@I1@": "Ändrad", "@I2@": "Kontrollera ID", "@I4@": "Nytt ID"})
        self.assertEqual([p.key for p in missing], ["@I3@"])
        self.assertIn("Saknas nu", render(new, old))
        self.assertEqual(compare(old, old), ({}, []))

    def test_sources(self):
        first, second, _ = analyze(parse(SAMPLE))
        self.assertIn("Testkälla", first.sources)
        self.assertNotIn("Saknar källa", first.flags)
        self.assertIn("Saknar källa", second.flags)
        bad = analyze(parse(SAMPLE.replace("0 @S1@", "0 @S2@")))
        self.assertIn("Bruten källreferens", bad[0].flags)

    def test_family_pointer(self):
        example = SAMPLE.replace("1 CHIL @I1@", "").replace("1 BIRT", "1 FAMC @F1@\n1 BIRT")
        self.assertIn("@I3@", analyze(parse(example))[0].parents)

    def test_files(self):
        from pathlib import Path
        import tempfile
        import sqlite3
        from contextlib import closing
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.ged"
            for encoding in ("utf-8-sig", "utf-16"):
                path.write_text(SAMPLE, encoding=encoding)
                people = read_gedcom(path)
                page = save(people, base=Path(tmp))
                self.assertIn("Testkälla", page.read_text(encoding="utf-8"))
                with closing(sqlite3.connect(page.with_name("rotkoll.sqlite"))) as db:
                    self.assertEqual(db.execute("SELECT COUNT(*) FROM people").fetchone()[0], 3)
                self.assertEqual(path.read_text(encoding=encoding), SAMPLE)

    def test_life_status(self):
        row = analyze(parse("0 @X@ INDI\n1 NAME Test\n1 DEAT Y"))[0]
        self.assertNotIn("livsstatus", row.flags)
        self.assertIn("Saknar födelseår", row.flags)

    def test_literal_linebreaks(self):
        data = "0 @P@ INDI\r\n1 NOTE First\nSecond\r\n2 CONC part\nThird\r\n1 SEX U"
        record = parse(data)["@P@"][1]
        self.assertEqual(record["NOTE"], ["First\nSecondpart\nThird"])
        self.assertEqual(record["SEX"], ["U"])
        with self.assertRaises(ValueError):
            parse("0 @P@ INDI\n1 NAME Test\nmalformed")

    def test_notes_are_not_citations(self):
        data = ("0 @P@ INDI\n1 NOTE https://example.org/private?token=hidden\n"
                "1 NOTE https://sok.riksarkivet.se/bildvisning/TEST_00000")
        person = analyze(parse(data))[0]
        self.assertIn("Länk utan källpost", person.flags)
        self.assertIn("TEST_00000", person.sources)
        self.assertNotIn("token=hidden", render([person]))

    def test_twins(self):
        data = SAMPLE.replace("1 BIRT", "1 BIRT\n2 NOTE Tvilling")
        first, second, _ = analyze(parse(data))
        for person in (first, second):
            self.assertIn("Tvilling nämnd", person.flags)
            self.assertNotIn("Möjlig dubblett", person.flags)

    def test_graph_uses_ids_even_for_identical_names(self):
        people = analyze(parse("""0 @A@ INDI
1 NAME Sam /Test/
0 @B@ INDI
1 NAME Sam /Test/
0 @C@ INDI
1 FAMC @F@
0 @F@ FAM
1 HUSB @A@
1 WIFE @B@
"""))
        self.assertEqual(people[2].parent_ids, ("@A@", "@B@"))
        self.assertIn('["@A@", "@B@"]', render(people))

    def test_graph_escapes_script_end(self):
        page = render(analyze(parse("0 @A@ INDI\n1 BIRT\n2 PLAC </script><script>bad")))
        self.assertNotIn("</script><script>bad", page)
        self.assertIn(r"\u003c/script>", page)

    def test_profile(self):
        people = analyze(parse("""0 @A@ INDI
1 EVEN Alias
2 TYPE Namnvariant
1 BURI
2 DATE 1 JAN 1900
0 @B@ INDI
0 @F@ FAM
1 HUSB @A@
1 WIFE @B@
"""))
        self.assertEqual(people[0].partners, ("@B@",))
        self.assertIn(("Namnvariant", "Alias"), people[0].events)
        self.assertIn(("Begravning", "1 JAN 1900"), people[0].events)
