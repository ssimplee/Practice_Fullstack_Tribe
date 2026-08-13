# Practice_Fullstack_Tribe

ReAct exercise for building a minimal sales agent with tools.

Current progress:

- Mock Python tools are implemented in `src/sales_tools.py`.
- A runnable Step 1 demo is available in `demo_step1_tools.py`.
- ReAct core loop (Thought -> Action -> Observation -> Final Answer) is implemented.
- LLM backend: **Qwen3-VL-8B** via SZU Smart Computing Center (OpenAI-compatible API).

## Setup

1. Install dependencies:

```powershell
pip install -r requirements.txt
```

2. Copy `.env.example` to `.env` and fill in your API key:

```powershell
Copy-Item .env.example .env
```

## Run the Qwen Agent

Requires campus network or VPN (endpoint: `model.ai.szu.edu.cn`).

```powershell
python run_qwen_agent.py
```

## Run the Step 1 tool demo (no API key needed)

```powershell
python demo_step1_tools.py
```

Run the interactive Step 1 tool tester:

```powershell
python interactive_step1_tools.py
```

## Test prompts and expected tools

| Prompt | Expected tool use |
| --- | --- |
| `What is the battery life of HEADSET-PRO?` | `search_product_faq` |
| `Is HEADSET-PRO available?` | `query_inventory` |
| `How much for 2 HEADSET-PRO with 5% discount?` | `estimate_order_total` |
| `Is HEADSET-PRO available and how much for 2 with 5% discount?` | `query_inventory` + `estimate_order_total` |
| `Tell me about LAPTOP-14 and estimate the price for 2 units.` | `search_product_faq` + `estimate_order_total` |
| `Can I buy 3 DOCK-USB-C?` | `query_inventory` |

Mock product IDs:

```text
LAPTOP-14
HEADSET-PRO
DOCK-USB-C
```
