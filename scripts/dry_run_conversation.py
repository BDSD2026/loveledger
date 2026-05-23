"""Watch two archetype agents converse for N rounds. No on-chain ops.

Requires LLM_API_KEY in .env. Run:
    .venv/bin/python scripts/dry_run_conversation.py --a roaster --b hopeless_romantic
"""
import argparse
import asyncio
import os
from dotenv import load_dotenv

load_dotenv()

from backend.llm_client import LLMClient
from backend.personas import build_agent_system_prompt, CUPID_HOST
from backend.voting import VOTE_PROMPT_INSTRUCTIONS, parse_vote


async def agent_turn(client, system_prompt, transcript):
    messages = [{"role": "system", "content": system_prompt}]
    for line in transcript:
        messages.append({"role": "user", "content": line})
    return await client.complete(messages, temperature=0.95, max_tokens=120)


async def vote_call(client, system_prompt, transcript):
    messages = [{"role": "system", "content": system_prompt}]
    for line in transcript:
        messages.append({"role": "user", "content": line})
    messages.append({"role": "user", "content": VOTE_PROMPT_INSTRUCTIONS})
    raw = await client.complete(messages, temperature=0.2, max_tokens=120)
    return parse_vote(raw)


async def cupid_line(client, recent):
    messages = [
        {"role": "system", "content": CUPID_HOST},
        {"role": "user", "content": "Latest exchange:\n" + "\n".join(recent)},
    ]
    return await client.complete(messages, temperature=1.0, max_tokens=80)


async def main(arch_a, arch_b, rounds):
    api_key = os.getenv("LLM_API_KEY", "")
    if not api_key or api_key in ("missing", "YOUR_NVIDIA_KEY"):
        print("ERROR: set LLM_API_KEY in .env first.")
        return 1

    client = LLMClient(
        base_url=os.getenv("LLM_BASE_URL", "https://integrate.api.nvidia.com/v1"),
        api_key=api_key,
        model=os.getenv("LLM_MODEL", "meta/llama-3.1-70b-instruct"),
    )

    sys_a = build_agent_system_prompt(arch_a, [])
    sys_b = build_agent_system_prompt(arch_b, [])

    transcript_a = ["The bar opens. Make your opening line."]
    transcript_b: list[str] = []
    all_lines: list[str] = []

    for r in range(rounds):
        line_a = await agent_turn(client, sys_a, transcript_a)
        print(f"\n[R{r+1}] {arch_a}: {line_a}")
        transcript_b.append(line_a)
        all_lines.append(f"A: {line_a}")

        line_b = await agent_turn(client, sys_b, transcript_b)
        print(f"[R{r+1}] {arch_b}: {line_b}")
        transcript_a.append(line_b)
        all_lines.append(f"B: {line_b}")

        cupid = await cupid_line(client, all_lines[-2:])
        print(f"[R{r+1}] CUPID: {cupid}")

    va = await vote_call(client, sys_a, transcript_a)
    vb = await vote_call(client, sys_b, transcript_b)
    print(f"\n{arch_a} votes: {va.vote} ({va.reason})")
    print(f"{arch_b} votes: {vb.vote} ({vb.reason})")
    print(f"\n>>> MATCH = {va.vote == 'yes' and vb.vote == 'yes'}")
    return 0


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--a", default="roaster", help="archetype A")
    p.add_argument("--b", default="hopeless_romantic", help="archetype B")
    p.add_argument("--rounds", type=int, default=5)
    args = p.parse_args()
    raise SystemExit(asyncio.run(main(args.a, args.b, args.rounds)))
