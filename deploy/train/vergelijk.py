"""Laat zien wat de getrainde adapter doet: hetzelfde model, met en zonder adapter."""
import json
import os

import torch
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
HIER = os.path.dirname(os.path.abspath(__file__))
ADAPTER = os.environ.get("ADAPTER", os.path.join(HIER, "adapter"))
VRAGEN = json.loads(os.environ.get("VRAGEN", '["Wie ben je?", "In welke taal antwoord je?", "Wat doe je als je iets niet weet?"]'))

torch.set_num_threads(4)
tokenizer = AutoTokenizer.from_pretrained(MODEL)


def antwoord(model, vraag: str) -> str:
    berichten = [{"role": "user", "content": vraag}]
    tekst = tokenizer.apply_chat_template(berichten, tokenize=False, add_generation_prompt=True)
    invoer = tokenizer(tekst, return_tensors="pt")
    with torch.no_grad():
        uit = model.generate(**invoer, max_new_tokens=60, do_sample=False,
                             pad_token_id=tokenizer.eos_token_id)
    return tokenizer.decode(uit[0][invoer["input_ids"].shape[1]:], skip_special_tokens=True).strip()


basis = AutoModelForCausalLM.from_pretrained(MODEL, dtype=torch.float32).eval()
print("  === zonder adapter (het gewone model) ===", flush=True)
zonder = {vraag: antwoord(basis, vraag) for vraag in VRAGEN}
for vraag, tekst in zonder.items():
    print(f"   {vraag}\n     {tekst[:200]}\n", flush=True)

met = PeftModel.from_pretrained(basis, ADAPTER).eval()
print("  === met de adapter die net getraind is ===", flush=True)
for vraag in VRAGEN:
    tekst = antwoord(met, vraag)
    print(f"   {vraag}\n     {tekst[:200]}\n", flush=True)
