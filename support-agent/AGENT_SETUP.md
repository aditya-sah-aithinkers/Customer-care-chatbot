# Agent setup: the language model + triage, policy and checker agents

Agent code: agent/ (llm.py, mcp_tools.py, triage.py, policy_agent.py, checker.py, orchestrator.py,
            prompts.py, util.py, chat.py, check_llm.py)
Tests:      tests/ (scripted.py, test_agent.py, test_multi_agent.py, plus the tool/RAG/policy tests)

1. pip install -r requirements.txt

2. Get a FREE key (pick one, takes about a minute, no card needed for either):
     Gemini  https://aistudio.google.com/apikey      -> GEMINI_API_KEY
     Groq    https://console.groq.com/keys           -> GROQ_API_KEY
   Copy .env.example to .env (if you do not have one) and set LLM_PROVIDER and the key.
   NEVER commit .env or paste the key anywhere public.

3. Check the model BEFORE building on it:
     python agent/check_llm.py --list-models     (see which model names your key can use)
     python agent/check_llm.py                   (3 checks; the 3rd one is tool calling)
   If the default model name is rejected, set LLM_MODEL in .env to one from the list.
   A model that fails the tool-calling checks is not usable here: pick another.

4. On a fresh demo database, seed and initialize it:
     python db/seed.py
     python db/apply_migrations.py
     python rag/ingest.py
   The seed script recreates the shop schema. If you need to preserve existing
   demo data, skip the seed and run only any required migrations and ingestion.

5. Chat. You are "signed in" as the email you pass; the agent can only touch that customer's orders:
     python agent/chat.py --email ravi@example.com
   Try:  "What is your return policy for gift cards?"
         "Where is my order E1001?"
         "I want to return order E1001, it is too small"
         "Write me a poem about the ocean"          (off-topic: triage stops it)
     (E1013 belongs to mina@example.com, E1014 to john@example.com, E1007 to omar@example.com ...)
   Or use the web chat:  uvicorn ui.app:app --reload   then open http://127.0.0.1:8000

Local, unlimited, private option (needs a decent computer, about 8 GB of free RAM):
   install Ollama from ollama.com, then:  ollama pull qwen3:8b   and set LLM_PROVIDER=ollama in .env

THE THREE AGENTS (agent/orchestrator.py runs them for every message, in the terminal and the web chat)
  1. Triage   no tools. Classifies the message (refund, delivery, policy question, off-topic ...).
              Clear messages ("return order E1001", "where is my parcel", "hi") are classified by
              keyword rules with NO model call; only unclear ones go to the model.
              Off-topic messages get a polite refusal and stop here.
              Its answer is only a hint for the policy agent; an order number the customer never
              wrote is thrown away.
  2. Policy   searches policy, calls the tools, drafts the reply (2-6 model calls).
  3. Checker  no tools. Code checks on every reply (amounts, order numbers, ticket numbers, "your refund
              is done" claims, other people's emails), using everything the tools showed in this chat,
              including refunds made in earlier sessions. When the reply states shop policy, one model
              call also reviews it against the retrieved policy passages. The reviewer must QUOTE the
              wrong words from the draft; a rejection that quotes nothing (small models like to copy their
              own rule list) is ignored. A rejected draft is revised ONCE, then checked again.
              Rejected twice -> a human gets a ticket and the customer is told so.

Modes (the defaults are the fast ones):
                     triage                              checker
  auto (default)     rules, model only if unsure         code checks + model review for policy answers
  model / full       model every time                    code checks + model review every time
  code               -                                   code checks only
  off                no triage                           no checks
  Terminal:  python agent/chat.py --email ... --triage auto|model|off --checker auto|full|code|off
  Web chat:  AGENT_TRIAGE=... and AGENT_CHECKER=... in .env

Typical model calls per message with the defaults: order or return question 2-4, policy question 3-5,
off-topic 1. The terminal shows every step with a timer, the web chat shows it in the timeline.

SPEED ON A LOCAL MODEL (Ollama on a CPU)
  Most of the time goes into READING the prompt, not writing the answer: the policy agent's instructions
  + 17 tool descriptions are about 2,300 tokens, which takes a CPU a minute or more. Ollama remembers
  the last prompt it read, so the policy agent's next step is fast. Any OTHER prompt (the triage or
  checker model) makes it forget, and the next message pays the full minute again. That is why the
  defaults avoid those calls when they are not needed.
  More speed, in order of effect:
    - a GPU (even a small one): Ollama uses it automatically; check with  ollama ps  (PROCESSOR column)
    - a smaller model: ollama pull qwen3:4b  and  LLM_MODEL=qwen3:4b  (faster, a bit less accurate)
    - a free cloud model (Groq or Gemini, step 2): a few seconds per message
    - keep  LLM_REASONING_EFFORT=none  (the default for Ollama): qwen3 "thinking" takes minutes on a CPU

The code checks are heuristics: they can reject a correct reply that does arithmetic of its own (e.g.
"4.48 left" computed rather than returned by a tool); the reply is then revised, which costs extra calls
but never lets a wrong claim through.

DEMO DATA CHANGES WHEN YOU USE IT
  Refunds, cancellations and tickets are real rows in the demo database. If you (or the tool console's
  scenario buttons in the web UI) refunded E1001 once, the agent will correctly say it was already
  refunded.
  In the web chat:
    Database     shows every table (orders with refunded / store credit / still refundable, refunds,
                 tickets, emails, the activity log ...). Rows changed since the last reset are
                 highlighted, and it refreshes after every reply while it is open.
    Reset data   puts everything back to the starting state (about 15 seconds) and starts a new chat.
  From a terminal:   python db/seed.py   then   python db/apply_migrations.py

Free tiers have request limits. If you see "too many requests", wait a minute, or raise
LLM_MIN_INTERVAL (fallback models: LLM_FALLBACK_MODELS). Free tiers can also use your prompts to
improve their models: never send real customer data (yours is mock data, so this is fine).

Tests (need the test database, see SETUP.md):   python -m pytest
  A scripted stand-in plays the model (tests/scripted.py), so no key or internet is needed.
