> **Confluence**
>
> - **Confluence Cloud (nieuwe editor):** typ `/markdown` en plak onderstaande inhoud vanaf de eerste kop (##), _of_ gebruik _Markdown importeren_ / plakken als de editor dat ondersteunt.
> - **Oudere Confluence / Wiki Markup:** gebruik de bijlage onderaan dit document: kopieer het blok _Confluence Wiki Markup_ en plak via _Insert_ → _Markup_ → **Confluence Wiki** (indien beschikbaar).
> - **Paginatitel in Confluence:** stel de paginatitel handmatig in (bijv. _Rapport gebruikersfeedback UI-varianten_); de eerste kop hieronder is bedoeld als hoofdkop _in_ de pagina.

---

## Rapport: gebruikersfeedback UI-varianten (terminalprototype)

### Doel

Drie varianten vergelijken bij het bereiken van de battle-ruimte en algemene bruikbaarheid.

### Samenvatting per variant

| Variant           | Navigatie naar battle                                      | Plus                                                | Min / aandachtspunten                                                                                       |
| ----------------- | ---------------------------------------------------------- | --------------------------------------------------- | ----------------------------------------------------------------------------------------------------------- |
| Minimal           | Werkt, maar voelt als giswerk                              | Rustig, clean                                       | Geen zicht op mogelijke acties; onduidelijk wat je kunt doen                                                |
| Guided            | Duidelijk                                                  | Commando-lijst per scherm wordt als prettig ervaren | Wens naar iets meer visuele ondersteuning (niet alleen tekst)                                               |
| Guided + tutorial | Zelfde lijst als guided; tutorial wordt deels overgeslagen | Commando-lijst fijn; tutorial als idee positief     | Zelfde wens naar grafiek/UI; tutorial moet passen bij het actieve scherm; niet bij elke start opnieuw tonen |

### Korte interpretatie

- **Minimal:** functioneel als alleen bevestigen dat je ergens bent, maar deelnemers missen _discoverability_ — bruikbaarheid wordt laag beoordeeld (voornamelijk giswerk).
- **Guided:** duidelijke winst door expliciete commando's; wordt als overzichtelijk en fijn om te gebruiken ervaren.
- **Tutorial + guided:** de lijst blijft het sterke punt; de tutorial wordt niet altijd gelezen. Wensen: contextuele uitleg (bij het scherm dat je ziet) en eenmalige onboarding, niet bij elke applicatiestart.

### Aanbevelingen (kort)

1. **Minimal alleen** gebruiken als je bewust test hoe mensen zonder hints zoeken — niet als standaard UI.
2. **Guided** als basis houden; optioneel lichte visuele hiërarchie of iconen toevoegen als je naar een rijkere UI gaat.
3. **Tutorial:** één keer tonen (of via instelling opnieuw tonen), inhoud koppelen aan het huidige scherm in plaats van algemene tekstblokken.
