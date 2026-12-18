# T3AutoRouter

Send one message. The router picks a Claude model and effort for it, starts a new T3 Code thread with your message, and replies with the thread id and the reason.

[How it works](how-it-works.html){.button} [Install](install.html){.button .secondary} [View on GitHub](https://github.com/ezrover/T3AutoRouter){.button .secondary}

The default uses unmodified Qwen3-Embedding-0.6B plus log prompt length. The packaged ridge head ranks Sonnet and Opus. Set `T3_ROUTER_CODEX_MODEL` to enable the GPT slot with an available Codex model. Medium is the default effort. The four-tier classifier is optional with `T3_ROUTER_POLICY=tiers`.

## One engine for all your chats

The first automatic task loads Qwen. Later tasks reuse it. Run `t3-router --router-engine status` to check it or `t3-router --router-engine stop` to release the memory. [See all engine controls](usage.html#keep-one-engine-running).

## Available routes and overrides

| Tier | Choose it when | Model, effort |
|---|---|---|
| trivial | One obvious step; a mistake is seen at once | Haiku 5.5, medium |
| standard | Clear goal and method; a test or a look confirms it | Sonnet 5.5, medium |
| hard | Cause unknown, parts interact, or a silent mistake costs money, data or security | Opus 5.5, medium |
| extreme | A whole system, proof or research with many dependent decisions | Fable 5.2, medium |

An override wins. Risk words set a minimum of hard for automatic choices. See [measured outcomes](outcomes.html).

## Where does my prompt go?

The local embedding engine receives the prompt. An external endpoint you configure also receives the embedding input. T3 sends the task to the selected provider.
