"""Een eigen adapter trainen: alleen op het ANTWOORD leren, niet op de vraag.

Werkt met elke HF-transformers-map als basismodel:
    MODEL=Qwen/Qwen2.5-0.5B-Instruct STAPPEN=600 python3 train-lora.py

Bij gewoon taalmodeltraining telt de vraag ook mee in het verlies; dan leert het model
vooral de vraag napraten. Hier wordt het verlies gemaskeerd zodat alleen de
antwoordtokens bijdragen -- dat is de manier waarop bijleren hoort te gaan.
"""
import json
import os
import time

import torch
from peft import LoraConfig, get_peft_model
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = os.environ.get("MODEL", "Qwen/Qwen2.5-0.5B-Instruct")
HIER = os.path.dirname(os.path.abspath(__file__))
VRAGEN = os.environ.get("VRAGEN", os.path.join(HIER, "oefenvragen.jsonl"))
UIT = os.environ.get("UIT", os.path.join(HIER, "adapter"))
STAPPEN = int(os.environ.get("STAPPEN", "600"))
WARMUP = 3
LENGTE = 256

torch.set_num_threads(int(os.environ.get("DRADEN", "4")))
tokenizer = AutoTokenizer.from_pretrained(MODEL)
model = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.float32)
model = get_peft_model(model, LoraConfig(
    r=8, lora_alpha=16, lora_dropout=0.0, bias="none", task_type="CAUSAL_LM",
    target_modules=["q_proj", "v_proj"]))

# Voorbeelden klaarzetten: de vraag wordt gemaskeerd (-100), het antwoord telt.
voorbeelden = []
for regel in open(VRAGEN, encoding="utf-8"):
    if not regel.strip():
        continue
    rij = json.loads(regel)
    vraag = tokenizer.apply_chat_template(
        [{"role": "user", "content": rij["vraag"]}], tokenize=False, add_generation_prompt=True)
    antwoord = rij["antwoord"] + tokenizer.eos_token
    v_id = tokenizer(vraag, add_special_tokens=False)["input_ids"]
    a_id = tokenizer(antwoord, add_special_tokens=False)["input_ids"]
    ids = (v_id + a_id)[:LENGTE]
    labels = ([-100] * len(v_id) + a_id)[:LENGTE]
    masker = [1] * len(ids)
    ids += [tokenizer.pad_token_id or 0] * (LENGTE - len(ids))
    labels += [-100] * (LENGTE - len(labels))
    masker += [0] * (LENGTE - len(masker))
    voorbeelden.append((torch.tensor([ids]), torch.tensor([masker]), torch.tensor([labels])))

print(f"  {len(voorbeelden)} voorbeelden, {STAPPEN} stappen", flush=True)
model.train()
optimizer = torch.optim.AdamW([p for p in model.parameters() if p.requires_grad], lr=3e-4)
tijden, verliezen = [], []
for stap in range(WARMUP + STAPPEN):
    ids, masker, labels = voorbeelden[stap % len(voorbeelden)]
    begin = time.time()
    uit = model(input_ids=ids, attention_mask=masker, labels=labels)
    uit.loss.backward()
    optimizer.step()
    optimizer.zero_grad()
    duur = time.time() - begin
    if stap >= WARMUP:
        tijden.append(duur)
        verliezen.append(float(uit.loss.detach()))
    if (stap + 1) % 100 == 0:
        laatste = sum(verliezen[-20:]) / max(1, len(verliezen[-20:]))
        print(f"   stap {stap + 1}: {duur:.2f} s per stap, verlies {laatste:.3f}", flush=True)

gemiddeld = sum(tijden) / len(tijden)
model.save_pretrained(UIT)
print(f"\n  klaar: {gemiddeld:.2f} s per stap, gemiddeld verlies "
      f"{sum(verliezen[-50:]) / 50:.3f} (eerste 50: {sum(verliezen[:50]) / 50:.3f})")
print(f"  adapter: {UIT}")
