![Rotkoll – lokal GEDCOM-granskning](banner.svg)

[![Tests](https://github.com/anga95/rotkoll/actions/workflows/tests.yml/badge.svg)](https://github.com/anga95/rotkoll/actions/workflows/tests.yml)
![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-155347)
![Offline](https://img.shields.io/badge/Offline-inga_beroenden-155347)

**Vilka personer saknar källor? Har två personer samma namn och födelseår? Vad ändrades sedan förra exporten?** Rotkoll läser en GEDCOM-fil på din dator och skapar en sökbar HTML-rapport och en SQLite-databas. Originalfilen lämnas orörd.

### Prova med fyra påhittade personer

På Mac eller Linux med Python 3.10 eller senare, kör följande i Terminal.

```sh
git clone https://github.com/anga95/rotkoll.git
cd rotkoll
python3 demo.py
```

Välj **Möjliga dubbletter** i rapporten. Båda posterna för Gamma Exempel visas. Prova sedan **Nya eller ändrade** för att se vilken post som fått ett annat födelseår. Inga paket behöver installeras.

### Granska ditt eget träd

Exportera trädet som GEDCOM och behåll filen utanför kodmappen. Byt ut sökvägarna nedan mot dina egna. På Mac kan du dra en fil från Finder till Terminal för att infoga sökvägen.

```sh
python3 rotkoll.py --open ~/Downloads/ny.ged
python3 rotkoll.py --open ~/Downloads/ny.ged --previous ~/Downloads/gammal.ged
```

Varje körning får en egen mapp under `~/.rotkoll/`. Öppna den via **Finder → Gå → Gå till mapp**. Utelämna `--open` om du vill skapa filerna utan att starta webbläsaren.

| Fil | Innehåll |
| --- | --- |
| `rapport.html` | Sökbara personuppgifter, föräldrar, källreferenser och granskningsförslag |
| `rotkoll.sqlite` | Aktuell översikt i tabellen `people`, en rad per person |

### Så tolkar du resultatet

- **Möjlig dubblett** betyder samma normaliserade namn och första fyrsiffriga födelseår. Två olika personer kan matcha. Slå aldrig ihop poster utan ytterligare belägg.
- **Utan källspår** betyder att läsaren varken hittat en användbar SOUR-post eller en webblänk i personens NOTE- eller WWW-fält. Familjens källor och specialfält kan saknas. En webblänk är ingen garanti för källans innehåll.
- **Länk utan källpost** visar personer med webblänkar men utan användbar SOUR-referens. För Riksarkivets bildvisning visas bild-ID, för andra länkar normalt bara domännamnet.
- **Tvilling nämnd** visas separat om födelseanteckningen för en möjlig dubblett nämner tvilling på svenska eller engelska. Kontrollera båda posterna manuellt.
- **Föräldrar** hämtas via FAMC eller CHIL och HUSB/WIFE. Olika typer av föräldraskap särskiljs inte.
- **Jämförelse** förutsätter stabila person-ID:n i två exporter från samma träd. Ändrat namn markeras för kontroll. Även omordnade uppgifter kan ge utslag. Ett saknat ID bevisar inte att någon raderats.
- **Livsstatus** är en manuell kontrollpunkt. Verktyget avgör aldrig vilka personer som får publiceras.

### Integritet och avgränsningar

Rotkoll gör inga nätverksanrop och synkroniserar inte med släktforskningssajter. Rapporten innehåller inbyggd JavaScript för filtrering. GEDCOM-text visas som text. Ingen bild eller extern länk hämtas.

**Både rapport och databas kan innehålla levande personers uppgifter i klartext.** Skydda mappen, kontrollera eventuell molnsynk och dela aldrig egna filer i ärenden eller pull requests. Ta bort körningens mapp när den inte längre behövs.

Läsaren stödjer ett urval av GEDCOM i UTF-8 och UTF-16 med BOM. Den är avsedd för granskning. Behåll originalexporten för arkivering, inklusive eventuella separata mediefiler. Rapporten och databasen kan inte återskapa hela trädet.

### Utveckling

Kör `python3 -m unittest -v`. Använd enbart syntetiska testdata. Git ignorerar alla filer utom projektets uttryckligen listade filer.

### Släktvägar

Öppna rapporten och välj en startperson. Växla mellan anor och efterkommande.
Välj en punkt för att se vägen, personens källor och eventuella bildlänkar till
Riksarkivet. Rapportsidan gör inga automatiska arkivsökningar. När du själv
öppnar en bildlänk kontaktar webbläsaren Riksarkivet.

- **Platser** räknar varje väg. **Unika personer** räknar varje ID en gång.
- **Jämför** följer en kortaste väg via en gemensam ana. GEDCOM-länkar kan
  även avse adoptivfamiljer. Halvsläktskap särskiljs inte.
- **Forskningskö** visar granskningsflaggor i den valda grenen, närmaste led först.
- En grön punkt betyder att det finns ett källspår på personen. Kontrollera
  alltid föräldralänkarna separat. Vyn begränsas till 20 led och 1 500 platser.

### Personkort och favoriter

Håll pekaren över en punkt för namn och år. Öppna personkortet med ett klick
på punkten eller namnet i tabellen. Där kan du följa familjelänkar och läsa
fler uppgifter ur exporten. Ett frågetecken betyder att årtal saknas.

Stjärnan sparar personens ID i webbläsarens lokala lagring för den aktuella
rapportfilen. Öppna samma fil i samma webbläsarprofil för att återse favoriter.
En ny rapport har en egen lista. Privat läge eller rensade webbdata kan ta bort listan.
