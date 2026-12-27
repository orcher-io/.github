<p>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/orcher-io/.github/main/profile/assets/banner.svg">
    <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/orcher-io/.github/main/profile/assets/banner-light.svg">
    <img alt="ORCHER" src="https://raw.githubusercontent.com/orcher-io/.github/main/profile/assets/banner.svg" width="100%">
  </picture>
</p>

<p align="center"><sub>Workflows that finish, even when the process running them doesn't.</sub></p>

<br />

ORCHER is a durable execution engine. You write workflows as ordinary code in
Rust, TypeScript, Python, Go or Java. The engine records each step as it
completes, so a crash, a deploy or a restart resumes the run where it stopped
instead of starting it over, or losing it.

- <img height="14" src="https://octicons-col.vercel.app/sync/38BDF0"> **Resumes, never restarts**: a dead worker's runs move to a live one and carry on from the last finished step
- <img height="14" src="https://octicons-col.vercel.app/code/38BDF0"> **Plain code**: decorators and macros on async functions, with no DSL and no YAML
- <img height="14" src="https://octicons-col.vercel.app/clock/38BDF0"> **Durable timers and events**: sleep for days or wait on an outside signal, with nothing kept running
- <img height="14" src="https://octicons-col.vercel.app/iterations/38BDF0"> **Retries with intent**: per-task retry policies, and error types that are never retried
- <img height="14" src="https://octicons-col.vercel.app/history/38BDF0"> **Safe to change**: a resumed run is replayed from its journal, and code that no longer matches it is held with a clear error instead of taking a different path
- <img height="14" src="https://octicons-col.vercel.app/zap/38BDF0"> **Written in Rust**: one small engine binary backed by Postgres

<br />

### <img height="16" src="https://octicons-col.vercel.app/play/38BDF0"> Try it in five minutes

Install the [CLI](https://github.com/orcher-io/cli), start an engine on your machine (it needs Docker), and create a project:

```bash
brew install orcher-io/tap/orcher        # or: cargo, pip, npm install orcher
orcher dev start                         # a local engine on localhost:50051
orcher new rust hello && cd hello        # or: python, typescript
cargo run -- worker                      # the worker, in one terminal
cargo run -- start Ada                   # start a workflow, in another
```

To see a crash survived, the [quickstart](https://github.com/orcher-io/quickstart)
runs an order workflow you can kill halfway through, and a new worker ships the
order without charging it twice:

```rust
#[workflow(name = "order")]
async fn order(ctx: WorkflowContext, order_id: String) -> Result<String> {
    let charged: String = ctx.execute_task(charge, order_id.clone()).await?;
    ctx.sleep(Duration::from_secs(10)).await?; // kept by the engine, not the worker
    let shipped: String = ctx.execute_task(ship, order_id).await?;
    Ok(format!("{charged}, then {shipped}"))
}
```

<details>
<summary>Show in Python</summary>

```python
@workflow(name="order")
async def order(ctx: WorkflowContext, order_id: str) -> str:
    charged = await ctx.execute_task(charge, order_id=order_id)
    await ctx.sleep(timedelta(seconds=10))  # kept by the engine, not the worker
    shipped = await ctx.execute_task(ship, order_id=order_id)
    return f"{charged}, then {shipped}"
```

</details>

<details>
<summary>Show in TypeScript</summary>

```typescript
@Workflow({ name: 'order' })
export class Order {
  async run(ctx: WorkflowContext, orderId: string): Promise<string> {
    const charged = await ctx.executeTask(orderTasks.charge, orderId);
    await ctx.sleep(Duration.fromSeconds(10)); // kept by the engine, not the worker
    const shipped = await ctx.executeTask(orderTasks.ship, orderId);
    return `${charged}, then ${shipped}`;
  }
}
```

</details>

The full walkthrough is in [**orcher-io/quickstart**](https://github.com/orcher-io/quickstart).

<br />

### <img height="16" src="https://octicons-col.vercel.app/sparkle-fill/38BDF0"> Built for AI agents

An agent is a long, expensive, unpredictable workflow, which is what durable
execution is for:

- **Finished model calls are not repeated**: a finished call is journaled, so a crashed agent resumes without paying for, or getting a different answer from, the same call again
- **Finished tool calls are not repeated**: a step that sent an email or charged a card is not run again when the run resumes. A step cut off by a crash runs again, so give side effects an idempotency key ([guarantees](https://docs.orcher.io/guides/core/guarantees))
- **People in the loop**: wait hours or days for an approval, with a deadline, and nothing kept running
- **Flaky APIs**: retry rate limits and timeouts with backoff, and never retry a request that can't succeed
- **Room for context**: up to 8 MiB per step by default, configurable, and a clear error above it

The quickstart's [agent example](https://github.com/orcher-io/quickstart#-5-an-ai-agent-that-waits-for-approval)
drafts a reply with a model, waits for a person to approve it, then sends it.
CI kills its worker while it waits and checks that the model was called once
and the email sent once.

<br />

### <img height="16" src="https://octicons-col.vercel.app/package/38BDF0"> SDKs

| | Install | Repository |
|---|---|---|
| <img height="14" src="https://cdn.simpleicons.org/rust/CE422B"> **Rust** | `cargo add orcher-sdk` | [sdk-rust](https://github.com/orcher-io/sdk-rust) <a href="https://crates.io/crates/orcher-sdk"><img align="right" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fcrates.io%2Fapi%2Fv1%2Fcrates%2Forcher-sdk&query=%24.crate.max_version&prefix=v&label=crates.io&style=flat-square&labelColor=0a0a0a&color=04B385&cacheSeconds=600" alt="crates.io"></a> |
| <img height="14" src="https://cdn.simpleicons.org/typescript/3178C6"> **TypeScript** | `npm install @orcher/sdk` | [sdk-ts](https://github.com/orcher-io/sdk-ts) <a href="https://www.npmjs.com/package/@orcher/sdk"><img align="right" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fregistry.npmjs.org%2F%40orcher%2Fsdk%2Flatest&query=%24.version&prefix=v&label=npm&style=flat-square&labelColor=0a0a0a&color=04B385&cacheSeconds=600" alt="npm"></a> |
| <img height="14" src="https://cdn.simpleicons.org/python/3776AB"> **Python** | `pip install orcher-sdk` | [sdk-py](https://github.com/orcher-io/sdk-py) <a href="https://pypi.org/project/orcher-sdk/"><img align="right" src="https://img.shields.io/badge/dynamic/json?url=https%3A%2F%2Fpypi.org%2Fpypi%2Forcher-sdk%2Fjson&query=%24.info.version&prefix=v&label=pypi&style=flat-square&labelColor=0a0a0a&color=04B385&cacheSeconds=600" alt="PyPI"></a> |
| <img height="14" src="https://cdn.simpleicons.org/go/00ADD8"> **Go** | `go get github.com/orcher-io/sdk-go` | [sdk-go](https://github.com/orcher-io/sdk-go) <a href="https://pkg.go.dev/github.com/orcher-io/sdk-go"><img align="right" src="https://img.shields.io/github/v/tag/orcher-io/sdk-go?label=go&style=flat-square&labelColor=0a0a0a&color=04B385&cacheSeconds=600" alt="Go module"></a> |
| <img height="14" src="https://cdn.simpleicons.org/openjdk/E76F00"> **Java** | [`io.orcher:orcher-sdk`](https://github.com/orcher-io/sdk-java#install) | [sdk-java](https://github.com/orcher-io/sdk-java) <a href="https://central.sonatype.com/artifact/io.orcher/orcher-sdk"><img align="right" src="https://img.shields.io/maven-central/v/io.orcher/orcher-sdk?label=maven&style=flat-square&labelColor=0a0a0a&color=04B385&cacheSeconds=600" alt="Maven Central"></a> |

The engine itself is in [**orcher-io/orcher**](https://github.com/orcher-io/orcher).
All five SDKs are built on [**sdk-core**](https://github.com/orcher-io/sdk-core),
a shared Rust core that handles the connection, the workers and replay, so the
SDKs behave the same. The wire protocol is in [**protos**](https://github.com/orcher-io/protos), and the
[**CLI**](https://github.com/orcher-io/cli) runs a local engine and drives workflows on any engine.

<br />

### <img height="16" src="https://octicons-col.vercel.app/info/38BDF0"> Status

Everything is open source under Apache-2.0: the
[engine](https://github.com/orcher-io/orcher), the SDKs, the core, the protocol
and the CLI. Use it for anything, production included. The engine also ships
as a container image, `ghcr.io/orcher-io/orcher`.

ORCHER is in **developer preview**, which means APIs may change between minor
releases until 1.0. Every change is listed in each repository's changelog.

<br />

### <img height="16" src="https://octicons-col.vercel.app/comment-discussion/38BDF0"> Get involved

- Questions and ideas: [Discussions](https://github.com/orcher-io/quickstart/discussions)
- Chat: [Discord](https://discord.gg/38gKYBUqjZ)
- Bugs and feature requests: open an issue in the repository it concerns
- Security reports: privately, as described in our [security policy](https://github.com/orcher-io/.github/blob/main/SECURITY.md)
- News: join the list at [orcher.io](https://orcher.io)

<sub>Rust, TypeScript, Python, Go and Java logos are trademarks of their respective owners, shown to indicate the languages each SDK is for.</sub>
