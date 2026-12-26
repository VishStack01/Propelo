# Dependencies: what was considered

Versions, licences and sizes were measured on 26 December 2026 by installing each package from PyPI into an empty
folder. "Size" includes everything it pulls in. No code from any of these is in Propelo yet.

| Candidate | Version | Licence | Packages, size | For | Against | Proposal |
|---|---|---|---|---|---|---|
| [Pydantic AI](https://pydantic.dev/docs/ai/overview/) (slim) | 2.84.0 | MIT | 17, 31 MB | Typed tools; tool calls that [wait for approval](https://pydantic.dev/docs/ai/tools-toolsets/deferred-tools/) and carry on later; many providers; MCP | Moves fast; would replace our own provider code | No, [decided in Stage 2](adr-0001-model-loop.md) |
| Our own loop on `providers.py` | in the repo | MIT | 0 new | Nothing to follow; five providers already streamed | Tool calling for five providers is ours to write and keep up | **Chosen in Stage 2** |
| LangGraph | 1.3.6 | MIT | 38, 58 MB | Checkpoints and interrupts | [Checkpoints alone don't keep a run alive](https://temporal.io/blog/temporal-langgraph-plugin-durable-execution); we already keep state in SQLite | No |
| Claude Agent SDK | 0.2.205 | MIT | 30, 346 MB | Strong hooks and permissions | [Runs the Claude Code program](https://code.claude.com/docs/en/agent-sdk/overview.md), with file and shell tools; one provider; ten times the size of our installer | No |
| OpenAI Agents SDK | 0.30.0 | MIT | 38, 63 MB | Simple | Nothing the first two lack | No |
| [MCP Python SDK](https://pypi.org/project/mcp/) | 2.4.1 | MIT | 28, 34 MB | The standard way to reach other services | Version 2 is a large change from version 1 | **Use in Stage 5**, pinned |
| [Browser Use](https://github.com/browser-use/browser-use) | 1.0.12 | MIT | 60, 133 MB | Popular; works with many models | The model writes and runs Python against the browser. Its usage statistics, on unless turned off, [include the addresses visited](https://docs.browser-use.com/open-source/development/monitoring/telemetry) | No. Our form engine does one job, and sends only through the gate |
| Playwright | 1.66.1 | Apache 2.0 | 2, 167 MB | Reliable | Size; we already speak to Chrome directly | Tests only, as now |
| [Cua Driver](https://github.com/trycua/cua) | not installed | MIT | not measured | Works in Mac and Windows apps in the background | Young; its maker tells people to uninstall a sister package over security problems | Look again in Stage 6 |
| [Agent Skills format](https://agentskills.io/specification.md) | open format | | | The same SKILL.md our repository already uses | `allowed-tools` is marked experimental, and [OWASP lists](https://owasp.org/www-project-agentic-skills-top-10/) attacks through skills | **Use the format in Stage 4**; never trust a skill's own list of permissions |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | 2.0.4 | Apache 2.0 | 2, 13 to 21 MB to download | Speech to text without the internet, on both systems, without numpy | One more native library to sign | **Chosen, 27 December**: [voice-and-notch.md](../desktop/voice-and-notch.md) |
| Hermes Agent | not installed | MIT | not measured | Skills and memory to learn from | A whole product, not a library | Ideas only |
| agentes.chat, Skyvern | not installed | AGPL 3.0 (recorded 24 December) | | | Copying code would put Propelo under the same licence | Ideas only |

Open security reports: on 26 December 2026 PyPI listed none for the 66 packages that Pydantic AI and the MCP SDK bring.
The others were not looked up, because they were not chosen.
