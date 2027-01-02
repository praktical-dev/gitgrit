---
description: "Bring your own AI model to GitGrit: write standards an LLM judges, build stack maps, and cap spend with per-model token budgets by day, week or month."
---

# AI Standards & Budgets

Some rules can't be checked by reading a file name: *"a new engineer can run this service from the README"*, *"handlers never swallow errors"*. GitGrit can hand those to an AI model. You bring the model, GitGrit runs it inside the sandbox, and you decide how much it may spend.

AI is used for two things:

- **LLM standards**: standards whose `evaluate` asks a model for a verdict
- **The dependency map**: inferring each project's dependencies for the [stack map](stacks.md#the-stack-map)

<video class="gg-video" controls muted playsinline preload="metadata" poster="../../images/app/settings-llm.jpg" aria-label="LLM providers, roles and budgets in settings, then AI usage on the dashboard">
  <source src="../../videos/ai.webm" type="video/webm">
</video>

## Providers and roles

In **Workspace Settings → LLM Providers**, owners and admins add a provider with **Add provider**: pick its type, paste an API key, and GitGrit finds the models the key can use. Finding them takes a few seconds (each model gets one tiny call); the provider's row says *Finding models…* and fills in when it is done.

![LLM providers, roles and budgets in Workspace Settings](../images/app/settings-llm.jpg){ .gg-shot loading=lazy }

GitGrit calls each provider directly, with its own small client: there is no third-party AI library or gateway in between. Supported providers:

| Provider | API key | Base URL |
|---|---|---|
| **Anthropic**, **OpenAI**, **Google Gemini**, **Mistral**, **xAI**, **DeepSeek**, **Groq**, **OpenRouter** | The provider's API key | Leave empty |
| **Azure OpenAI** | The resource's key | `https://<resource>.openai.azure.com`. Model names are your deployment names |
| **AWS Bedrock** | A Bedrock API key (not an AWS access key) | `https://bedrock-runtime.<region>.amazonaws.com`. Empty is `us-west-2`. Enter the models by hand |
| **Google Vertex AI** | The whole JSON key file of a service account with the *Vertex AI User* role | `https://<region>-aiplatform.googleapis.com`. Empty is the global endpoint. Enter the models by hand; Gemini and Claude models work |
| **Ollama** | Any text | The server's address, like `http://ollama.internal:11434` |
| **LiteLLM Proxy**, **Other (OpenAI-compatible)**: vLLM, LM Studio, your own gateway | The gateway's key | The address that `/chat/completions` is added to, usually ending in `/v1` |

Keys are encrypted at rest and only reach the sandbox for the run that needs them. A Vertex AI key never does: the sandbox gets a token that ends within the hour.

Standards never name a provider. They use a **role**, and each role points at one provider and model:

| Role | Used for |
|---|---|
| **Reasoning** | judgement calls: reading docs, weighing evidence. Also builds the dependency map, unless you pick another model for it ([when the map is guessed](stacks.md#when-the-map-is-guessed-again)). |
| **Code** | reading and reviewing source code |

Swap the model behind a role and every standard that uses it follows, with no code change.

## Writing an LLM standard

Add an `llm` parameter to `evaluate` and ask a role for a verdict:

```python
def evaluate(project, llm):
    """A new engineer can run the service from the README alone."""
    verdict = llm.reasoning.evaluate(
        "Read the README and anything it links to. Can a new engineer set up, "
        "run and test this service locally from it alone? Look for required "
        "tools and versions, setup steps, how to run it and how to run tests."
    )
    return {
        "passed": verdict.passed,
        "score": 100 if verdict.passed else 40,
        "message": verdict.reason,
        "details": {"violations": verdict.violations},
    }
```

![An LLM standard](../images/app/standard-llm.jpg){ .gg-shot loading=lazy }

`llm.reasoning.evaluate(instructions)` runs an **agentic loop**: the model gets tools to list the repository's files and read them, decides for itself what to look at, and returns a structured verdict:

| Field | Type | Meaning |
|---|---|---|
| `passed` | `bool` | whether the repository meets the instructions |
| `reason` | `str` | one or two sentences on why |
| `violations` | `list[str]` | each specific problem it found |

Use `llm.code` the same way for code review. To get back more than a pass/fail, pass your own Pydantic model as `response_model=`.

Guardrails keep a confused model from running up a bill: at most 12 model round-trips and 20 tool calls per run, and large files are read in pages. The model never sees your Git token: it only sees tool results.

Every run logs what the model did (the role and model, each file it read, the tokens it spent, its verdict) on the run's page, so a surprising failure can be explained. Its tokens are counted against the model's [budget](#budgets) and shown under [AI usage](#ai-usage).

## Budgets

**Only models with a budget can run.** Nothing spends tokens until an owner or admin decides how much it may. Set budgets in **Workspace Settings → LLM Providers → Budgets**:

![AI budgets per model](../images/app/settings-budgets.jpg){ .gg-shot loading=lazy }

| Setting | |
|---|---|
| **Model** | budgets are per model, since providers price models apart |
| **Period** | **day**, **week** or **month**; the budget resets at the start of each |
| **Input** / **Output** | token limits, either or both |
| **Low at** | optional: warn when this much of the budget is left (for example 20%) |
| **At limit** | **Notify** owners and admins, or **Stop**: hold back new runs on the model until the period resets |

Each row shows what's been used this period, as a bar, and when it resets.

When a budget runs low or is used up, owners and admins get a [notification](notifications.md), and the dashboard's **AI budget low** light comes on. The **AI budget left** gauge shows every budgeted model's tank at a glance:

![AI budget gauges on the dashboard](../images/app/dashboard.jpg){ .gg-shot loading=lazy }

A run that a budget holds back (or a model with no budget) errors with a message that says so, and its commit has no score until it runs.

To spend less, run AI standards **on a schedule** instead of on every push: once a day on the default branch, with their latest result still in the project score ([Scheduled Standards](schedules.md)).

## AI usage

The dashboard's **AI usage** tab shows the tokens spent today, this week or this month:

![AI usage: per model, per category, per standard](../images/app/dashboard-ai-usage.jpg){ .gg-shot loading=lazy }

- **By provider & model**: input and output tokens and calls per model, beside its budget
- **By category**: **Dependency map** vs **LLM standards**
- **LLM standards**: each AI standard's share, so one that spends far more than the others stands out

## From the terminal

```sh
gitgrit llm provider add --type anthropic --key-stdin < key.txt
gitgrit llm provider list
gitgrit llm role set reasoning claude-sonnet-4-5
gitgrit llm role set code gpt-4.1-mini --provider OpenAI

gitgrit ai models                                  # models you can budget
gitgrit ai budget set claude-sonnet-4-5 --per month --input 20M --output 2M --low-at 20
gitgrit ai budget list
gitgrit ai usage --period week
```

The [REST API](../api/rest.md#ai) has the same under `llm/` and `ai/`.
