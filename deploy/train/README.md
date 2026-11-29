# Je eigen adapter trainen (Werdens Media LLM)

Een adapter is een klein bestand naast het basismodel dat gedrag leert: jouw toon, altijd
Nederlands, vaktermen. Het basismodel zelf blijft ongemoeid — zet je de adapter uit, dan
is alles weer als voorheen.

## Wat je nodig hebt

- Python met `torch` (CPU is genoeg), `transformers` en `peft`
- Een basismodel dat je van Hugging Face kunt halen (bijvoorbeeld `Qwen/Qwen2.5-0.5B-Instruct`)
- Voorbeelden: één bestand `oefenvragen.jsonl`, per regel `{"vraag": "...", "antwoord": "..."}`

In deze map staat een beginnetje van 41 voorbeeldvragen over de Werdens Media LLM zelf.

## Draaien

```bash
MODEL=Qwen/Qwen2.5-0.5B-Instruct STAPPEN=600 python3 train-lora.py
python3 vergelijk.py            # hetzelfde model, met en zonder adapter
```

De adapter komt in `adapter/`. Met `STAPPEN` bepaal je hoe lang je traint.

## Wat het op deze machine kost (gemeten, 4 rekenkracht-threads zonder videokaart)

| Wat | Gemeten |
|---|---|
| Tijd per stap (0,5B-model, 256 tokens) | 2,5 tot 2,8 s |
| Geheugen tijdens het trainen | 3,2 GB |
| Trainbare gewichten | 0,11% van het model |
| Grootte van de adapter | ongeveer 2 MB |
| Duizend voorbeelden, drie rondes | 2,3 uur |

## Wat wel en niet werkt

- **Alleen op het antwoord leren.** Het script maskeert de vraag in het verlies. Zonder die
  maskering leert het model vooral de vraag napraten en verandert er weinig bruikbaars.
- **Kort trainen levert niets op.** Een ronde van 23 stappen veranderde de antwoorden wel,
  maar leerde niets bruikbaars. Met 600 stappen op 41 voorbeelden antwoordde het model in
  de afgesproken stijl (het verlies zakte van 2,69 naar 0,045).
- **Veel voorbeelden verslaan veel stappen.** Met 41 voorbeelden leert het model die
  voorbeelden napraten. Voor echt gedrag heb je honderden tot duizenden gevarieerde
  voorbeelden nodig.
- **Feiten leer je er niet mee.** Nieuwe feiten horen bij de gereedschappen en de catalogus,
  niet bij een getraind model.

## De adapter aan de rekenkern geven

1. Zet de adapter om naar GGUF met `convert_lora_to_gguf.py` uit de llama.cpp-versie die
   bij je rekenkern hoort (dezelfde tag als `llama-server`), met hetzelfde basismodel.
2. Zet het pad in `WLLM_LORA` en herstart de engine. Op de statuspagina staat dan welke
   adapter meedoet.
3. llama.cpp kan adapters ook tijdens het draaien aan- en uitzetten via
   `POST /lora-adapters`.
