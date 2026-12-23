# Contributing

Issues and pull requests are welcome in every ORCHER repository. For anything
larger than a fix, open an issue first so the approach can be agreed before
you write it.

This guide covers the repositories that have none of their own. Where a
repository has a `CONTRIBUTING.md`, that one applies.

## Set up and check a change

The repository's README says what it needs. The workflows in its
`.github/workflows/` directory run on every pull request, so the commands in
them are the ones to run before you open yours.

## What we ask of a pull request

- **You answer for the change.** Use any tools you like, AI assistants
  included, but you must understand what you propose, have run it yourself,
  and reply to review comments yourself.
- **One change per pull request**, with a test that fails without it where the
  repository has tests.
- **Fill in the template.** Say what you ran and what you did not test.
- **Agent attribution is not accepted.** A commit or pull request description
  that credits a coding agent, through a co-author trailer, an agent's bot
  account as author or committer, or a "Generated with" footer, fails the
  `agent-attribution` check.

## Pull request titles

Pull requests are squash-merged, and the title becomes the commit message on
`main`. Titles follow [Conventional Commits](https://www.conventionalcommits.org),
and the `pr-title` check fails one that does not:

```
type(scope): description
```

The scope is optional. For example, `fix(query): keep the requested order` or
`docs: correct the install command`.

| Type | Use it for |
|------|------------|
| `feat` | something users can do that they could not before |
| `fix` | a bug fix |
| `perf` | a change that only makes something faster |
| `docs` | documentation |
| `refactor` | a code change that does not alter behavior |
| `test` | tests |
| `build`, `ci` | the build, dependencies or CI workflows |
| `style` | formatting |
| `chore` | anything else that users do not see, such as a release |
| `revert` | undoing an earlier change |

Mark a breaking change with `!` before the colon, as in
`feat!: remove the old options object`, and describe the migration in the pull
request.

Where releases are automated, the version and the changelog are generated from
these titles, so write the description for someone reading the changelog. If
the check fails, edit the title and it runs again. Commits inside the pull
request can be worded as you like.

## Security and conduct

Report a vulnerability as described in the
[security policy](https://github.com/orcher-io/.github/blob/main/SECURITY.md),
not in a public issue. The
[code of conduct](https://github.com/orcher-io/.github/blob/main/CODE_OF_CONDUCT.md)
applies everywhere in the organization.
