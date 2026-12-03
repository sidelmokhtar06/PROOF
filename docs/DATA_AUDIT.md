# Data audit: the museum fiches

What data PROOF uses, where it comes from, what is wrong with it (nothing, in the real data) and how the planted anomalies map to the museum's own rules. Checked on 3 Dec 2026 against the organisers' PDF.

## 1. The source

**"Musée du Futur 2046 — Contenus par catégorie"**, version of 3 Dec 2026, 76 pages. It is an export of the national app's data files (`src/data/exhibitions/`). It contains:

- **Mode de lecture** (page 3): the museum's editorial rules, applied to every fiche.
- **6 salles**. Each has a question, a **passport seal with a count** ("Sceau du Vivant · Nombre de fiches : 17"), a Before/After panel (2006 / 2026 / 2046) citing fiches, and 4 sections (2006–2016, 2016–2026, 2026–2036, 2036–2046).
- **104 fiches**. Each has `ID · titre`, then `date · niveau · Fiche <format>`, a quote, text sections (context, principle, ARIA, perspectives with links to other fiches), `SOURCES`, and sometimes `CHIFFRES CLÉS`.

### The museum's rules (Mode de lecture, quoted)

1. "Chaque fiche porte un des cinq niveaux de certitude": Fait historique vérifié, Technologie existante, Recherche en cours, Projection scientifique, Scénario imaginé pour 2046.
2. "Fait historique vérifié: événement daté, documenté par une source primaire ou institutionnelle."
3. "Les périodes 2006–2016 et 2016–2026 n'utilisent que les trois premiers niveaux ; 2026–2046 uniquement « Projection » ou « Scénario »."
4. The museum covers 2006–2046 ("104 fiches d'innovation (2006–2046)").
5. "Les rapprochements propres au musée portent la mention « Lecture du musée »."
6. "Quand une information n'est pas documentée, la fiche le dit plutôt que de l'inventer."
7. The Nuit de l'Info 2018 and 2020 fiches are deliberately placed in several salles (T-07, E-07, C-07, H-07).

## 2. Our copy of the data

| File | Content | Origin |
|---|---|---|
| `backend/proof/data/musee_fiches.json` | 104 fiches, fields `salle, periode, titre, date, niveau, format, sources` | Real, from the PDF |
| `backend/proof/data/salle_sante.json` | 5 scenarios on Salle 1; planted fiches M-18, M-19, M-20; patches on M-03 and M-14 | Invented (replay) |
| `frontend/prototype/index.html` (`SALLES`, `BASE`, `OTHER`, `PLANTED`, `DEMO_PATCH`) | Page copy of all the data | Same as the backend (a test checks it) |

The text sections (context, ARIA, impact…) are not copied: counting doesn't need them. Field names are ours; the national app's names are still to confirm.

## 3. Checks on the real data

| Check | Result |
|---|---|
| JSON vs PDF, all 104 fiches: title, date, level, section, salle, format, every source | **Exact match** |
| Seal counts vs fiches listed: 17 · 19 · 17 · 18 · 16 · 17 | **All correct**, total 104 |
| PROOF's 5 rules on all 104 fiches | **0 findings** |
| Fiche IDs cited in Before/After and Perspectives | All exist |
| Key figures repeated across salles (T-07/E-07: 4 023 participants, 554 équipes) | Consistent |
| IDs | Printed in the PDF: they are the app's own IDs |

**The real data has no anomalies.** The result PROOF checks, "Nombre de fiches : 17" for Salle 1, is printed in the official content.

Real but allowed:
- 37 projection/scenario fiches cite no source. Only facts must. Seven later additions (M-16, T-18, C-16, E-11, E-17, S-15, H-15, recognisable by their out-of-order IDs) do cite one.
- Dates are free text in about 25 formats ("Depuis 2014", "Fin des années 2000", "Printemps 2019"). PROOF reads the years with a heuristic.
- T-09 "Depuis 2014" sits in the 2016–2026 section: fine for a technology still in use.

## 4. The replay: planted anomalies and the rule each one breaks

Because the real data is clean, PROOF **replays** the three cases the brief asks for ("rejouer un cas"). Every planted error breaks a rule the museum wrote.

| Planted | Brief case | Museum rule broken | PROOF rule | Effect |
|---|---|---|---|---|
| M-18, second copy of M-07 | duplicated | Seal says 17; one innovation, one fiche | `CHK-FICHE-UNIQUE` | −1 |
| M-19 "Nouvelle fiche", no date, no level | missing | Rule 1 | `CHK-FICHE-COMPLETE` | −1 |
| M-20, dated 2051 | inconsistent | Rule 4 | `CHK-PERIODE` | −1 |
| M-14 shown as "Technologie existante" in 2036–2046 | inconsistent | Rule 3 | `CHK-NIVEAU-PERIODE` | 0, badge wrong |
| M-03 sources removed, still "Fait vérifié" | missing | Rule 2 | `CHK-SOURCE-FAIT` | 0, badge wrong |

The replayed salle counts **20**; confirming the three count findings gives back the seal's **17**.

## 5. How PROOF works on this data

1. **Result:** Salle 1 seal, "Nombre de fiches : 17".
2. **Source and rule:** the fiches M-01…M-17; count every published fiche of the salle once.
3. **Replay:** add 3 bad fiches and damage 2, so the salle counts 20.
4. **Checks:** the 5 rules above find 5 findings.
5. **Impact:** count findings take 20 → 17; badge findings change trust, not the count.
6. **Human decision:** confirm, reject or needs info, with a written reason and a reviewer. Status: needs attention, inconclusive or verified by checks. The original value is kept.
7. **Real data, every salle:** the same rules run on each salle's real fiches (API: one result per salle; page: "Le musée entier"). All 104 fiches, 6/6 seals exact, 0 findings. Only Salle 1 has the replay.

## 6. Open questions for the national-app team

- Is the seal's count **computed** from the fiche list or **written** in the data? If written, PROOF can check "declared count vs counted fiches", a real silent-error case.
- The real field names in `src/data/exhibitions/`.
- Where to put the "Vérifier avec PROOF" button (next to the seal). The BGH brief asks to "intégrer un contrôle à l'application que vous réalisez pour le sujet national".
