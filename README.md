# turborepo-cache-proxy

Proxy for a Phalanx-hosted Turborepo remote cache that exchanges Gafaelfawr auth for a cache token.

This application proxies the [Turborepo remote cache implemented by Ductors](https://github.com/ductors/turborepo-cache). With this cache deployed in [Phalanx](https://phalanx.lsst.io/), clients can use Gafaelfawr access tokens to authenticate with the cache proxy. The proxy streams the request to the Ductors cache, adding a static Bearer token for authentication.
The proxy also handles rewriting the path so that the cache is externally deployed with a URL prefix, such as `/turborepo-cache/`, while the Ductors cache expects requests at the root path (`/`).

The Turborepo cache is used by [Squareone](https://github.com/lsst-sqre/squareone) to speed up CI by caching build and test artifacts centrally across developer and CI environments.

## Development

`make init` sets up a development environment with uv and installs the lint hooks in your clone.
prek runs the hooks in `.pre-commit-config.yaml`.
`uv run --only-group=tox tox run -e lint` runs every hook, and `uv run --only-group=tox tox run -e lint,typing,py,coverage-report` runs all the checks of the `test` job in the CI workflow.

### Hook pins

Each hook repository in `.pre-commit-config.yaml` is pinned to a commit, and a comment names the tag of that commit:

```yaml
rev: 3e8a8703264a2f4a69428a0aa4dcb512790b2c8c  # frozen: v6.0.0
```

`make update-deps` runs `prek autoupdate --freeze --cooldown-days 7`, which moves each hook to its newest tag that is at least seven days old and updates the commit and the comment together.
The command also passes the tag patterns in the `PREK_EXCLUDE_TAGS` variable of the `Makefile` as `--exclude-tag` options, so that a hook doesn't move to a pre-release tag such as `v4.0.0-alpha.8` or `10.0.0b4`.
Don't run a plain `prek autoupdate`: it replaces the commits with tags, and it takes a pre-release when it is the newest tag.
The pin protects against a tag that is moved in the hook repository.
A pinned hook still installs its tool from PyPI.

### Dependency updates

`make update-deps` also updates every package in `uv.lock` to its newest release, and sets `UV_VERSION` in the workflows and the uv image in the `Dockerfile` to the newest uv release.
Only the hooks wait seven days, so the `uv-lock` hook can be at an older uv release than `uv.lock` and `UV_VERSION`.
`make update` runs `make update-deps` and then `make init`.

Dependabot opens a grouped pull request each month for each of:

- the GitHub Actions;
- the Docker base image;
- the hooks in `.pre-commit-config.yaml`, where it updates the commit and the comment of each pin together (the `pre-commit` updates).

Each of these updates waits seven days before it takes a release.
Dependabot security updates don't wait.

Dependabot has no version updates for the Python dependencies.
`uv.lock` changes with `make update-deps` or with a Dependabot security update.
A `pre-commit` update can move the `uv-lock` hook to a newer uv release than `UV_VERSION`.
Nothing compares these versions.
