# Crucible GitHub Actions

Reusable GitHub Actions owned by the Crucible team. Consumers can depend on the actions
in this repository to keep shared automation consistent across applications.

## Table of contents

- [Available Actions](#available-actions)
  - [Update Helm Chart](#update-helm-chart)
  - [Repository Configuration Checklist](#repository-configuration-checklist)
  - [Header Check](#header-check)
  - [NuGet Publish](#nuget-publish)
- [Reusable Workflows](#reusable-workflows)
  - [Build & Publish Image](#build--publish-image)
  - [CodeQL](#codeql)
  - [NuGet Release](#nuget-release)
  - [NuGet Relist](#nuget-relist)
  - [npm Release](#npm-release)
  - [.NET Build and Test](#net-build-and-test)
  - [npm Build and Test](#npm-build-and-test)
  - [Dependabot Auto-merge](#dependabot-auto-merge)
- [Continuous integration](#continuous-integration)
- [Dependabot](#dependabot)
- [Releasing](#releasing)
  - [Choosing the version bump](#choosing-the-version-bump)

## Available Actions

### Update Helm Chart

`actions/update-helm-chart` synchronizes a Helm chart with a newly published application
release and raises a pull request against `cmu-sei/helm-charts`.

The action:

- extracts a semantic version from the release tag
- infers the release type (`major`/`minor`/`patch`) from the existing `appVersion`
- updates the target chart's `appVersion`
- bumps the chart `version` based on the release type
- optionally bumps parent charts
- pushes a feature branch to the Helm charts repository and opens a PR
- skips all of the above for pre-releases, when the release notes contain `<!-- helm-chart-pr: false -->`, or when `enabled` is `false` (see [Skipping the helm-charts PR](#skipping-the-helm-charts-pr))

#### Inputs

| Name | Required | Description |
| --- | --- | --- |
| `app_name` | ✅ | Friendly application name used for commit and PR title, e.g. `TopoMojo API`. |
| `github_app_client_id` |  | GitHub App client ID that should mint a token for pushing to the Helm repo. Provide via a secret. |
| `github_app_private_key` |  | Private key for the GitHub App. Provide via a secret. Required when `github_app_client_id` is set. |
| `chart_file` | ✅ | Path to the application's `Chart.yaml` within the Helm repo, e.g. `charts/topomojo/charts/topomojo-api/Chart.yaml`. |
| `release_tag` |  | Tag from the calling workflow (defaults to `${{ github.event.release.tag_name }}`). |
| `parent_chart_file` |  | Optional path to a parent `Chart.yaml` that should be bumped. |
| `helm_chart_repo` |  | Helm charts repo (`cmu-sei/helm-charts` by default). |
| `helm_repo_token` |  | Optional repository token override. |
| `git_user_name` |  | Commit author name (`github-actions[bot]`). |
| `git_user_email` |  | Commit author email (`41898282+github-actions[bot]@users.noreply.github.com`). |
| `settings_file` |  | Path in the calling repo to the app settings file (e.g. `Player.Api/appsettings.json`). When set, enables the settings-sync phase. Omit to disable. |
| `settings_file_kind` |  | One of `dotnet-appsettings`, `dotnet-conf`, or `angular-settings`. Required when `settings_file` is set. |
| `enabled` |  | `true` (default) or `false`, in any case; empty counts as `true`, so an unset repository variable keeps the default. When `false`, the action skips every step and opens no PR. |

#### Outputs

- `skipped` – `true` when the run was skipped by `enabled: false`, a pre-release, or the release-notes marker (every other output is then empty), otherwise `false`
- `new_app_version` – parsed version string, e.g. `2.5.2`
- `release_type` – computed release type (`major`/`minor`/`patch`)
- `new_chart_version` – bumped chart version
- `parent_chart_update` – JSON object describing the parent chart bump
- `chart_modified` – `true` when an update was required
- `branch_name` – suggested feature branch for the PR
- `has_changes` – `true` when any files were modified
- `settings_changed` – `true` when settings were added or removed between the previous and new release tags
- `settings_added` – JSON object mapping added flattened setting keys to their leaf type
- `settings_added_values` – JSON object mapping each added key to the value written to `values.yaml`, as it reads there (`"http://localhost:4720/"`, `30`, `true`)
- `settings_removed` – JSON array of removed flattened setting keys
- `previous_release_tag` – resolved previous release tag (empty when no prior tag exists)

#### Skipping the helm-charts PR

By default every published final release opens a helm-charts PR. Pre-releases never do. A release counts as a pre-release when its **Set as a pre-release** box is checked, or when its tag or title contains `-rc` followed by anything but a letter a-z, or by nothing (`4.0.0-rc1`, `v4.0.0-rc.2`, `4.0.0-RC-3`), so a release candidate whose box was left unchecked is still skipped. The chart only tracks final releases, and the version read from `4.0.0-rc1` would be `4.0.0`, which isn't released yet. The job log notes whether the flag, the tag or the title matched. The calling workflows run on `published`, which doesn't fire again when a pre-release is promoted to a final release, so give the final release its own tag (`4.0.0` after `4.0.0-rc1`) to get its PR. A pre-release published under the final tag itself gets no PR when it is promoted: update the chart by hand, or delete the release and publish it again as a final release.

To publish a final release without a PR, put this line anywhere in the release notes:

```markdown
<!-- helm-chart-pr: false -->
```

GitHub does not render HTML comments, so the line does not show on the release page. Matching ignores case and the spaces around `helm-chart-pr:` and `false`. Notes without the line, or with `helm-chart-pr: true`, open the PR as before. On a skipped run the first step prints a notice in the job log and the run's annotations (`Skipping the helm-charts PR because the release notes contain <!-- helm-chart-pr: false -->.`), and every later step is skipped, so no branch is pushed and no PR is opened. The job still succeeds.

This is for releasing several apps at once. A bulk release is followed by one combined helm-charts PR covering every app, with setting defaults taken from the apps, so a per-app bot PR would only be superseded. A release of a single app leaves the marker out and gets its PR automatically.

The flag lives in the release notes because a `release` event carries nothing else a person or script can set per release: the release form has only a title, notes, a tag and a pre-release checkbox. The check lives in this action rather than in each calling workflow. All 21 Crucible app repositories call this action through the floating `update-helm-chart-v3` tag, so a minor release here reaches every one of them at once. Putting a job-level `if:` in each app's `update-helm-chart.yml` instead would take 21 PRs across 21 repositories, and any repository that missed one would keep opening superseded PRs. The cost of checking here is a runner that starts and stops within seconds on a skipped release.

`enabled: false` skips the action for every run of a calling workflow, regardless of the release notes. Use it to switch automatic PRs off for one repository.

A release skipped by the marker or by `enabled: false` leaves the chart's `appVersion` behind, so the next release that does open a PR bumps the chart version from there. It does not carry over settings added or removed in the skipped release; the combined PR has to include those. A skipped pre-release needs nothing extra when its tag carries a pre-release label (`4.0.0-rc1`) and an earlier final release exists: the next final release's settings are diffed against that final release, so the pre-release's settings come along (see [Settings sync](#settings-sync-optional)).

#### Settings sync (optional)

When `settings_file` and `settings_file_kind` are set, the action additionally diffs the settings file between the previous and new release tags and propagates added/removed leaf keys:

- Updates the `env:` block (for `dotnet-appsettings` and `dotnet-conf`) or `settings:` / `settingsYaml:` blocks (for `angular-settings`) in the child chart's `values.yaml`.
- Mirrors the same changes under the parent chart's subkey in the parent `values.yaml` when `parent_chart_file` is set and the subkey's block already exists. The subkey is derived from the chart folder name.
- Appends a "Settings changes to review" section to the helm-charts PR body listing each added key with the value written, and each removed key, so a human can check the values and update the hand-curated chart README.

For a final release, tags with a pre-release label right after the version (`-rc`, `-alpha`, `-beta`, `-preview` or `-dev`, as in `4.0.0-rc1` or `4.0.0-beta.2`) are passed over when picking the previous tag, since pre-releases don't reach the chart. Post-release builds such as `2.3.4-hotfix2` do, so they still count. A first final release has no earlier final to diff against. When its own pre-releases are the only earlier tags (`1.0.0` after `1.0.0-rc1`, which version sort puts above `1.0.0`), there is no previous tag, so every setting is listed as added. When an earlier version's pre-releases are (`1.0.1` after `1.0.0-rc2`, with no `1.0.0`), the nearest one is used, and settings it added aren't listed; add them by hand. Only the tag text counts: the lookup can't see a release's pre-release box or title. A pre-release that did reach the chart (an unflagged `-beta`, or a PR merged before pre-releases were skipped) is still passed over. Its keys are listed again in the next final release's PR, where keys the chart already has are left as they are and a key removed by hand since is written back. A key it added that the final release drops isn't removed; remove it by hand.

For `dotnet-appsettings`, a new key is inserted with the value the new `appsettings.json` gives it, because that is what the app uses when the setting isn't given: a blank such as `""`, `0` or `false` in the `env:` block sets the key and can change the app's behavior. Strings are double-quoted. Numbers of 1,000,000 or more are written as quoted strings too, because the API charts render env values with `tpl ($val | toString)`, which turns an unquoted `6000000000` into `6e+09`, a value .NET's configuration binder can't read as an `int` or `long`. `appsettings.json` strings are often development values (localhost URLs, connection strings), so the PR body lists every value written for a reviewer to replace where needed. Every new key for `dotnet-conf` and `angular-settings` gets a blank placeholder by type (`""`, `false`, `0`), because a sample `.conf`'s commented lines are mostly examples (`# Pod__Url = pve1.local`), and an Angular `settings.json` holds development URLs. A key the chart already has is never changed. No README edits are made automatically. Re-running the action for the same release is a no-op.

Only the added and removed key lines change. The `values.yaml` files are edited as a YAML round-trip, so comments, quoting, block-sequence indentation (the `helm create` style, with list items indented under their key), and long unindented scalars are all preserved. Additions are appended inside the patched block: a blank line separating it from the next key stays after the new keys, and so do any comments dedented out of the block to introduce that next key. This matters because helm-charts compares a parent chart's subkey block against the child `values.yaml` as raw text in CI — any incidental reformatting desyncs the pair and fails the check.

##### Choosing between `dotnet-appsettings` and `dotnet-conf`

Both kinds target ASP.NET Core configuration files and emit the same `Section__Key` flat-key shape into the chart's `env:` block. Pick the one that matches the file your app ships:

| | `dotnet-appsettings` | `dotnet-conf` |
| --- | --- | --- |
| **File format** | JSON (with optional JSONC `//` and `/* */` comments) | INI-style: `Section__Key = value`, optionally prefixed with `#` to comment out a default |
| **Typical filename** | `appsettings.json` | `appsettings.conf` |
| **Values for new keys** | The value the JSON sets, as a string, number or bool (strings, and numbers of 1,000,000 or more, quoted) | None: the format is untyped, so every new key is added as `""` |
| **Nested objects** | Walks the JSON tree to build `Section__Key` keys | Authors already write `Section__Key` directly; the parser just collects them line-by-line |
| **Scalar arrays** | First element emitted as `Key__0` | Authors typically write `Key__0 = ...` directly; collected as-is |
| **Comments** | JSONC line/block comments stripped before parsing | Lines starting with `#` (including dividers like `####`) are tolerated; entries are recognized whether commented out or active |
| **Duplicate keys** | Last value wins (standard JSON semantics) | First occurrence wins; later duplicates (e.g., the example/dev sections at the bottom of `appsettings.conf`) are ignored |

If the source file is a hybrid you control, prefer `dotnet-appsettings` so new keys get their real defaults. Use `dotnet-conf` when the upstream project distributes a `.conf` file — feeding that text to the JSON parser would fail.

When `settings_file` is set the action checks out the calling repository at `release_tag` with full tag history into a `source/` sub-path. Consumers do not need to add their own `actions/checkout` step.

#### Example Usage

```yaml
name: Update Helm Chart

on:
  release:
    types: [published]

jobs:
  update:
    runs-on: ubuntu-latest
    steps:
      - name: Update Helm chart
        uses: cmu-sei/Crucible-Github-Actions/actions/update-helm-chart@update-helm-chart-v3
        with:
          app_name: TopoMojo API
          github_app_client_id: ${{ secrets.CRUCIBLE_HELM_UPDATE_CLIENT_ID }}
          github_app_private_key: ${{ secrets.CRUCIBLE_HELM_UPDATE_PRIVATE_KEY }}
          chart_file: charts/topomojo/charts/topomojo-api/Chart.yaml
          parent_chart_file: charts/topomojo/Chart.yaml
```

### Repository Configuration Checklist

1. **Create credentials** for pushing to `cmu-sei/helm-charts`.
   - Preferred: register a GitHub App with `contents:write` and `pull_request:write`, install it on `cmu-sei/helm-charts`, and store the app client ID and private key as repository secrets (e.g., `CRUCIBLE_HELM_UPDATE_CLIENT_ID`/`CRUCIBLE_HELM_UPDATE_PRIVATE_KEY`).
   - Alternative: use a fine-grained PAT limited to the Helm charts repo and store as `HELM_CHARTS_TOKEN`; pass it via the optional `helm_repo_token` input.
2. **Add the workflow** (example above) to the application repository.
   - Trigger on `release` with `types: [published]`.
3. **Reference the action** by pinning the floating major tag (e.g. `update-helm-chart-v3`).
4. **Provide chart paths** that match the structure in `cmu-sei/helm-charts`.
   - `chart_file` must point at the child chart’s `Chart.yaml`.
   - `parent_chart_file` should list any umbrella chart `Chart.yaml` files that need a version bump.

When the workflow runs on a release event it will push a feature branch directly to
`cmu-sei/helm-charts` (or your configured `helm_chart_repo`) named `update-<slug>-<version>` and open a PR titled
`<App name> to <version>`.

### Header Check

`actions/header` enforces that every tracked file carries the standard Crucible license header. It can optionally use block comments when a language does not support line comments. A file already counts as marked if it contains the chosen license's line (for `mit-sei`, `Released under a MIT (SEI)-style license` or `Released under an MIT (SEI)-style license`; for `bsd-3-clause`, `Released under a 3 Clause BSD-style license`), so a repo's own header wording is not marked twice; paths listed in a `.headerignore` file (gitignore-style) are skipped.

#### Inputs

| Name | Required | Description |
| --- | --- | --- |
| `github_token` | ✅ | Token with push rights to the calling repository (usually `${{ secrets.GITHUB_TOKEN }}`). |
| `use_block_comments` |  | Set to `true` to wrap the header in `/* */` style comments. Defaults to `false` so the script prefers single-line prefixes. |
| `license` |  | License the header carries: `mit-sei` (default) or `bsd-3-clause` (TopoMojo, whose repos are BSD 3-clause). A file already carrying that license's line is left alone; an unknown value fails the job. |

#### Example Usage

```yaml
jobs:
  headers:
    runs-on: ubuntu-latest
    steps:
      - uses: cmu-sei/Crucible-Github-Actions/actions/header@header-v1
        with:
          github_token: ${{ secrets.GITHUB_TOKEN }}
          use_block_comments: false
```

Call this action from `pull_request` (or `push`) workflows only; it refuses to run on `pull_request_target`, `issue_comment` and `workflow_run`, because it checks out and pushes to the PR head.

The action checks out the current branch, runs `header.py` to add missing headers, and automatically commits/pushes fixes when changes are detected.

#### Exempting files with `.headerignore`

Some files should never receive the Crucible header — for example, vendored sources or files managed by external tooling that carry their own upstream license. To exempt them, add a `.headerignore` file at the root of the calling repository. It uses gitignore-style syntax:

- One pattern per line; blank lines and lines starting with `#` are ignored.
- Glob patterns are matched against each file's repo-relative, forward-slash path (e.g. `*.md`, `vendor/**`).
- A directory pattern (a bare directory name or one with a trailing slash, e.g. `.agents/`) exempts everything beneath it.

```gitignore
# .headerignore — files managed by external tooling; do not add SEI headers.
.agents/
.claude/
```

Matched files are logged as `skipping (ignored): <path>` and left untouched. When no `.headerignore` file is present, every supported file is checked as before.

### NuGet Publish

`actions/nuget-publish` publishes a package packed by [NuGet Release](#nuget-release) with `auth-mode: trusted` to nuget.org using NuGet trusted publishing, so no long-lived push key is stored. It downloads the `nupkg-<PackageId>-<version>` run artifact, exchanges the job's OIDC token for a short-lived API key with `NuGet/login`, pushes, optionally unlists, and creates the GitHub release/tag, in the same order as NuGet Release's api-key path.

It is a composite action and not a step of the reusable workflow because nuget.org only accepts a token whose `job_workflow_ref` claim is a workflow file **in the publishing repository**. A job of a reusable workflow carries the reusable workflow's claim (`cmu-sei/Crucible-Github-Actions/.github/workflows/nuget-release.yaml@...`), which nuget.org rejects with HTTP 401. A composite action runs inside the calling job, so the claim names the caller's own workflow file.

#### nuget.org setup

On nuget.org, under **Trusted Publishing**, add a policy for the caller:

- **Repository Owner:** `cmu-sei`
- **Repository:** the API repository, e.g. `Alloy.Api`
- **Workflow File:** the caller's file name only, e.g. `build-client.yml`
- **Environment:** leave empty unless the publish job sets `environment:`
- **Scopes:** Push (new packages, or new versions of existing ones), plus **Unlist** when the caller sets `unlist: true`. The short-lived key gets exactly the policy's scopes; a policy with no scopes selected gets all of them.

`nuget-user` is the nuget.org profile name of the user who **created** that policy, not the owning organization and not an email address. Store it as an Actions variable (`vars.NUGET_USER`) or secret (`secrets.NUGET_USER`); both can be passed to an action's inputs.

#### Inputs

| Name | Required | Description | Default |
| --- | --- | --- | --- |
| `package-id` | ✅ | PackageId to publish (NuGet Release's `package-id` output). | |
| `version` | ✅ | Package version (NuGet Release's `version` output). | |
| `nuget-user` | ✅ | nuget.org profile name of the policy creator. | |
| `artifact-name` |  | Run artifact holding the package. | `nupkg-<package-id>-<version>` |
| `unlist` |  | Unlist the version on nuget.org right after pushing (API client convention), with the same short-lived key. The policy must include the **Unlist** scope. | `false` |
| `github-release` |  | `release` = tag + GitHub release with the `.nupkg` attached; `tag` = tag only; `none` = skip. | `release` |
| `release-tag` |  | Tag name. | `<package-id>.<version>` |
| `github-token` |  | Token that creates the tag/release. | `${{ github.token }}` |

#### Required Permissions

The calling job grants `id-token: write` (for `NuGet/login`) and `contents: write` (tag + GitHub release; `contents: read` with `github-release: none`).

#### Example Usage

API repository (`.github/workflows/build-client.yml`), shown for alloy.api. The `pack` job runs NuGet Release with `auth-mode: trusted`, which stops after uploading the package artifact; the `publish` job, defined in the caller's own file, publishes it:

```yaml
name: Build Client Package

on:
  workflow_dispatch:
    inputs:
      clientVersion:
        description: "Version of the Client package"
        required: true

permissions: {}

jobs:
  pack:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/nuget-release.yaml@nuget-v1
    permissions:
      contents: read
    with:
      version: ${{ inputs.clientVersion }}
      project: Alloy.Api.Client/Alloy.Api.Client.csproj
      openapi-project: Alloy.Api
      description: NSwag generated client for Crucible's Alloy.Api
      auth-mode: trusted

  publish:
    needs: pack
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    permissions:
      contents: write          # tag + GitHub release with the .nupkg
      id-token: write          # NuGet trusted publishing (OIDC -> short-lived push key)
    steps:
      - uses: cmu-sei/Crucible-Github-Actions/actions/nuget-publish@nuget-v1
        with:
          package-id: ${{ needs.pack.outputs.package-id }}
          version: ${{ needs.pack.outputs.version }}
          nuget-user: ${{ vars.NUGET_USER }}
          unlist: true
```

The action belongs to the `nuget` release family, so pin it with the same `nuget-v1` tag as NuGet Release.

## Reusable Workflows

### Build & Publish Image

`.github/workflows/docker-build.yaml` is a `workflow_call` reusable workflow that builds Docker images with Buildx, applies standard semver/ref tagging via `docker/metadata-action`, and optionally pushes to Docker Hub. It can also build a secondary target stage (e.g., a worker image) using the same tag set.

#### Inputs

| Name | Required | Description |
| --- | --- | --- |
| `imageName` | ✅ | Base image name such as `cmusei/myapp`. |
| `tagName` |  | Explicit tag override. When omitted, tags are inferred from semver, branches, or tags. |
| `dockerfilePath` |  | Path to the Dockerfile (`./Dockerfile` by default). |
| `additionalTarget` |  | Optional extra build stage to publish (tags will be suffixed with `-<target>`). |
| `push` |  | Set to `false` to force a build-only run even outside PRs. Defaults to `true` on non-PR events. |
| `versionMode` |  | How to inject version at build time: `none` (default), `npm`, or `csproj`. |
| `versionFiles` |  | Newline-separated file paths to update (used by `npm` mode to set version in `package.json` files before build). |
| `buildArgs` |  | Optional Docker build args (newline-separated `key=value`). |
| `platforms` |  | Comma-separated target platforms; default `linux/amd64,linux/arm64`. |
| `preBuildCommands` |  | Optional shell commands to run before the Docker build (e.g., fetch artifacts). |
| `startupTest` |  | Run a startup test after building the default stage; default `true`. |
| `startupTestPath` |  | Health endpoint path to check (must start with `/`). Empty means try the default list. |
| `startupTestEnv` |  | Additional environment variables for the startup test (newline-separated `KEY=VALUE`, applied after defaults; blank lines and lines starting with `#` are skipped). |

#### Startup test

The workflow runs a startup test by default (`startupTest: true`) for every platform before pushing the image. The test starts a throwaway Postgres container (`postgres:17.6`) and runs the built image in the Postgres container's network namespace. It then polls the app's health endpoints for up to 120 seconds and fails the job if the container exits or does not respond with HTTP 200 within the timeout. No request runs past the deadline, and a response that arrives after it does not count.

The app runs with these environment variables (in this order), then `startupTestEnv` (leading whitespace is trimmed and blank and `#` comment lines are skipped, as `docker --env-file` reads them; error messages give the line number counting every line):

- `Database__Provider=PostgreSQL`
- `ConnectionStrings__PostgreSQL=Server=localhost;Port=5432;Database=startuptest;Username=postgres;Password=startuptest`
- `Database__ConnectionString=` (same connection string)
- `Oidc__RequireHttpsMetadata=false`
- `GameEngine__ClientId=startuptest`
- `GameEngine__ClientSecret=startuptest`

The port is the numerically lowest TCP entry of the image's `ExposedPorts`; if none, port 8080. When `startupTestPath` is set, only that path is checked. Otherwise the test tries `/api/health/ready`, `/api/health/version`, `/api/status`, `/` in order: a path that answers any other non-200 code (404, 401, a redirect) or does not answer moves on to the next one, and the first path that answers 5xx is used from then on (logged as `Startup test: using <path> (answered <code>)`), so the test passes only when that path returns 200. An app whose `/api/health/ready` returns 503 therefore fails rather than passing on `/api/health/version`.

UIs whose nginx falls back to `index.html` answer 200 on any path, so they pass on `/api/health/ready`.

On failure the test prints the last 200 lines of the container's logs in a collapsed group. Only the default stage is tested; `additionalTarget` images (such as `debug`) are not tested.

Opt out by setting `startupTest: false` when the image exits by design, needs services other than Postgres, listens on a port other than its lowest EXPOSEd TCP port (or 8080 with no EXPOSE), or needs more than 120 seconds to start:

```yaml
jobs:
  docker:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/docker-build.yaml@docker-v1
    with:
      imageName: cmusei/myapp
      startupTest: false
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_PASSWORD: ${{ secrets.DOCKERHUB_PASSWORD }}
```

#### Required Secrets

- `DOCKERHUB_USERNAME`
- `DOCKERHUB_PASSWORD`

#### Example Usage

```yaml
jobs:
  docker:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/docker-build.yaml@docker-v1
    with:
      imageName: cmusei/topomojo-api
      additionalTarget: worker
    secrets:
      DOCKERHUB_USERNAME: ${{ secrets.DOCKERHUB_USERNAME }}
      DOCKERHUB_PASSWORD: ${{ secrets.DOCKERHUB_PASSWORD }}
```

Callers inherit the workflow’s caching, tagging, and push logic without duplicating build boilerplate across repositories.

### CodeQL

`.github/workflows/codeql.yaml` is a `workflow_call` reusable workflow that runs CodeQL code scanning (`github/codeql-action` v4) so each repository's CodeQL file can be a short caller instead of its own copy of the analysis steps.

- **`plan`** validates `languages` and `build-mode` against an allowlist and builds a matrix of `{language, build-mode}` entries. The `actions` language (the caller's own GitHub Actions workflows) is always added unless `include-actions` is `false`.
- **`analyze`** runs one job per language: checkout, CodeQL init, an optional manual build, and analysis, uploading results to the repository's **Security → Code scanning** tab under the category `/language:<language>`.

Build modes: interpreted languages (`javascript-typescript`, `python`, `ruby`, `rust`) and `actions` always use `none`. C# defaults to `none` (no build needed); set `build-mode` to `autobuild` or `manual` to analyze a real build instead (the .NET SDK is then installed from the repository's `global.json`). Other compiled languages (`go`, `java-kotlin`, `c-cpp`, `swift`) use `autobuild`, or `manual` when requested; Go also installs the toolchain from `go.mod`, which must be at the repository root. `build-mode` applies to every compiled language in a single call, so pass one compiled language per caller (the expected use).

The query suite (default `security-extended`), the central `paths-ignore` list (`**/node_modules/**`, `**/dist/**`, `**/bin/**`, `**/obj/**`) and the central query exclusions (`actions/unpinned-tag`) are defined in this workflow, so changing them here and cutting a `codeql` release updates every caller. The `plan` job merges them with any caller exclusions into a single CodeQL config (logged as `Config: {...}`).

This repository scans itself with the same workflow — see `.github/workflows/codeql-analysis.yml` — and is a working caller example.

#### Inputs

| Name | Required | Description | Default |
| --- | --- | --- | --- |
| `languages` | ✅ | Comma-separated CodeQL languages, e.g. `csharp` or `javascript-typescript`. | |
| `include-actions` |  | Also scan the caller's GitHub Actions workflows (`actions` language). | `true` |
| `build-mode` |  | C# build mode: `none`, `autobuild`, or `manual`. Other compiled languages use `autobuild` unless this is `manual`. | `none` |
| `build-command` |  | Shell command run between init and analyze when `build-mode` is `manual` (e.g. `dotnet build Alloy.Api -c Release`). Required for `manual`. | `""` |
| `query-suite` |  | CodeQL query suite: `default` (CodeQL's default suite; no `queries` is passed), or one of the named suites `security-extended`, `security-and-quality`, `security-experimental`. Any other value fails the `plan` job. | `security-extended` |
| `runs-on` |  | Runner label for the analyze jobs. | `ubuntu-24.04` |
| `timeout-minutes` |  | Timeout for each analyze job. | `30` |
| `paths-ignore` |  | Newline-separated glob patterns to exclude, appended to the central list (`node_modules`, `dist`, `bin`, `obj`). Entries are trimmed, blank lines dropped; tabs or control characters fail the `plan` job. | `""` |
| `exclude-queries` |  | Comma-separated CodeQL query IDs to exclude (e.g. `cs/log-forging,js/xss`), appended to the central exclusions (`actions/unpinned-tag`). An ID not shaped like `<lang>/<query>` fails the `plan` job. | `""` |

#### Required Permissions

The shared workflow declares no permissions of its own (`permissions: {}` at the top level); the calling job must grant:

```yaml
permissions:
  actions: read
  contents: read
  security-events: write
```

#### Example Usage

API repository (`.github/workflows/codeql-analysis.yml`):

```yaml
name: CodeQL

# Keep the repo's existing `on:` block as-is when migrating (trigger clean-up is deferred).
on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
  schedule:
    - cron: "0 5 * * 5"

permissions: {}

jobs:
  codeql:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/codeql.yaml@codeql-v1
    permissions:
      actions: read
      contents: read
      security-events: write
    with:
      languages: csharp
```

UI repository (`.github/workflows/codeql-analysis.yml`):

```yaml
name: CodeQL

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]
  schedule:
    - cron: "0 13 * * 6"

permissions: {}

jobs:
  codeql:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/codeql.yaml@codeql-v1
    permissions:
      actions: read
      contents: read
      security-events: write
    with:
      languages: javascript-typescript
```

When migrating an existing CodeQL workflow, keep the repo's existing `on:` block; trigger clean-up is a separate effort.

#### Excluding paths and queries

Callers can add repository-specific exclusions; they are appended to (never replace) the central ones, and duplicates are dropped:

```yaml
    with:
      languages: csharp
      paths-ignore: |
        **/Migrations/**
        **/*.Tests/**
      exclude-queries: cs/log-forging
```

For interpreted languages and `build-mode: none`, `paths-ignore` removes the matching files from analysis entirely. For traced builds (`autobuild` / `manual`) CodeQL still extracts every compiled file, so `paths-ignore` only filters alerts in those paths out of the results. Paths that only exist after a build (for example NSwag-generated client code) are therefore only worth excluding under `build-mode: autobuild` or `manual`; with the default `none` they are never scanned in the first place. `exclude-queries` drops the listed queries' results for every language in the call. Central exclusions cannot be removed by callers.

Migration notes:

- CodeQL v4 rejects the old language aliases: callers migrating from `javascript` must use `javascript-typescript`.
- `swift` analysis needs a macOS runner, so set `runs-on` (for example `macos-15`) for it.
- The `actions/unpinned-tag` query is in the central exclusion list (merged into `query-filters` by the `plan` job, and not removable by callers) by org decision: consumers reference Crucible-Github-Actions by floating per-family tags (e.g. `@codeql-v1`) so that fixes propagate without a PR in every repository, and the rule would otherwise fire permanently on every caller. Pin third-party actions by commit SHA where you want that guarantee.

### NuGet Release

`.github/workflows/nuget-release.yaml` is a `workflow_call` reusable workflow that builds, packs and publishes a NuGet package to nuget.org, then tags the commit and (by default) creates a GitHub release with the `.nupkg` attached. It replaces the per-repository client-package workflows in the API repositories and crucible-common-dotnet's release + apply-tag pair.

It covers both package shapes in use:

- **API client packages** (set `openapi-project`): build the API, export its OpenAPI document with `dotnet swagger tofile`, run NSwag in the client project's directory to generate the client, then pack the client project.
- **Plain libraries** (crucible-common-dotnet): pack the project directly.

The job runs validate → setup .NET → resolve metadata → (generate OpenAPI client) → pack → upload artifact → push → (unlist) → GitHub release/tag. Push comes before the tag/release, so a failed push never leaves an orphaned tag. `dry-run: true` stops after the artifact upload (`nupkg-<PackageId>-<version>`), which is how a new caller is validated without credentials.

Package metadata is set at pack time, so nothing is patched into the `.nuspec` afterwards: authors and company `Carnegie Mellon University/Software Engineering Institute`, `PackageLicenseExpression` `MIT`, project URL `https://github.com/cmu-sei/crucible`, and the repository URL/commit of the caller. The package id comes from the project's `PackageId` (the project name unless overridden).

Behaviour the callers rely on:

- The .NET SDK comes from the repository's `global.json`; set `dotnet-version` only for repositories without one.
- `dotnet tool restore` runs **inside** `openapi-project`, so a `.config/dotnet-tools.json` either there or at the repository root works. The Swashbuckle CLI version in that manifest (`swashbuckle.aspnetcore.cli`) must match the API's `Swashbuckle.AspNetCore` package version.
- NSwag runs **inside** the client project's directory via `npx --no-install nswag run`, so that directory needs a `package.json` declaring `nswag` (`npm ci` is used when a `package-lock.json` is present, `npm install` otherwise), and `nswag.json` must set `"runtime": "Net100"` (NSwag 14.x).
- The release tag defaults to `<PackageId>.<version>` (for example `Alloy.Api.Client.1.2.3`), the format the API repositories already use.
- Versions with SemVer build metadata (`1.2.3+abc`) are rejected: NuGet drops the metadata from the package file name.
- Runs are serialized per caller repository and `project` (concurrency group, `cancel-in-progress: false`). GitHub still cancels an older *pending* run in the same group when a newer one queues, so dispatch releases of the same project one at a time.
- `description` may contain `,` and `;` (escaped for MSBuild before `dotnet pack`).

#### Inputs

| Name | Required | Description | Default |
| --- | --- | --- | --- |
| `version` | ✅ | Package version (SemVer, e.g. `1.2.3` or `1.2.3-rc.1`). A leading `v` is stripped; anything else that is not SemVer fails the run before checkout. | |
| `project` | ✅ | Path to the `.csproj` to pack, e.g. `Alloy.Api.Client/Alloy.Api.Client.csproj`. | |
| `openapi-project` |  | API project directory. When set, the OpenAPI document is exported from it and NSwag is run in the client project's directory. | `""` |
| `openapi-assembly` |  | API assembly name. | `openapi-project` directory name |
| `openapi-document` |  | Swagger document name passed to `dotnet swagger tofile`. | `v1` |
| `openapi-output` |  | File name NSwag reads, written next to the client project (`openapi.json` for TopoMojo). | `swagger.json` |
| `dotnet-version` |  | SDK to install when the repository has no `global.json` (e.g. `10.0.x`). Leave empty to use `global.json`. | `""` |
| `description` |  | Package description. | the project's own `<Description>` |
| `license-expression` |  | SPDX license expression for the package (letters, digits, `.`, `+`, `-`, parentheses, spaces). Empty keeps the project's own license metadata, e.g. a `<PackageLicenseFile>`, which NuGet won't combine with an expression (NU5033). | `MIT` |
| `include-symbols` |  | Also produce and push a `.snupkg` symbols package. | `false` |
| `unlist` |  | Unlist the version on nuget.org right after pushing (API client convention; re-list with [NuGet Relist](#nuget-relist)). | `false` |
| `github-release` |  | `release` = tag + GitHub release with the `.nupkg` attached; `tag` = tag only; `none` = skip. | `release` |
| `release-tag` |  | Tag name. | `<PackageId>.<version>` |
| `auth-mode` |  | `api-key` (push with the `NUGET_APIKEY` secret) or `trusted` (pack and upload the artifact only; the caller publishes with [NuGet Publish](#nuget-publish), see [Trusted publishing](#trusted-publishing)). | `api-key` |
| `dry-run` |  | Build and pack only; skip push, unlist and GitHub release. | `false` |

#### Secrets

Both are optional at the workflow level; which ones a caller needs depends on its mode.

| Name | Needed when | Description |
| --- | --- | --- |
| `NUGET_APIKEY` | `auth-mode: api-key` and not `dry-run` | nuget.org push key. |
| `NUGET_APIKEY_UNLIST` | `unlist: true`, `auth-mode: api-key` and not `dry-run` | nuget.org key with unlist scope. |

#### Outputs

| Name | Description |
| --- | --- |
| `package-id` | Resolved `PackageId`. |
| `version` | Normalized version (leading `v` stripped). |

#### Required Permissions

The workflow declares no top-level `permissions:` block on purpose: a called workflow that requests more than its caller grants fails at startup, so the job inherits the calling job's grant. The calling job grants:

```yaml
permissions:
  contents: write      # tag + GitHub release
```

An `auth-mode: trusted` or `dry-run: true` caller needs nothing beyond `contents: read` (checkout); the trusted-publishing job that runs [NuGet Publish](#nuget-publish) grants its own permissions.

#### Example Usage

API repository (`.github/workflows/build-client.yml`), shown for alloy.api:

```yaml
name: Build Client Package

on:
  workflow_dispatch:
    inputs:
      clientVersion:
        description: "Version of the Client package"
        required: true

permissions: {}

jobs:
  release:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/nuget-release.yaml@nuget-v1
    permissions:
      contents: write          # tag + GitHub release with the .nupkg
    with:
      version: ${{ inputs.clientVersion }}
      project: Alloy.Api.Client/Alloy.Api.Client.csproj
      openapi-project: Alloy.Api
      description: NSwag generated client for Crucible's Alloy.Api
      unlist: true
    secrets:
      NUGET_APIKEY: ${{ secrets.NUGET_APIKEY }}
      NUGET_APIKEY_UNLIST: ${{ secrets.NUGET_APIKEY_UNLIST }}
```

Library repository (crucible-common-dotnet `.github/workflows/release-package.yml`, replacing its push-to-nuget job and `apply-tag.yml`):

```yaml
name: Release package to NuGet

on:
  workflow_dispatch:
    inputs:
      packageName:
        description: "The NuGet package (which corresponds to a Crucible.Common project) you want to release"
        required: true
        type: choice
        options:
          - Crucible.Common.Authentication
          - Crucible.Common.EntityEvents
          - Crucible.Common.ServiceDefaults
          - Crucible.Common.Utilities
      versionNumber:
        description: "A semver version string (e.g. 1.0.0)"
        required: true
        type: string

permissions: {}

jobs:
  build-and-test:
    uses: ./.github/workflows/build-and-test.yml
    permissions:
      contents: read

  release:
    needs: build-and-test
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/nuget-release.yaml@nuget-v1
    permissions:
      contents: write          # tag (created only after a successful push)
    with:
      version: ${{ inputs.versionNumber }}
      project: src/${{ inputs.packageName }}/${{ inputs.packageName }}.csproj
      include-symbols: true
      dotnet-version: "10.0.x"     # repo has no global.json
      github-release: tag
      release-tag: ${{ inputs.packageName }}-${{ inputs.versionNumber }}
    secrets:
      NUGET_APIKEY: ${{ secrets.NUGET_APIKEY }}
```

In the library example, `release-tag` is built from the raw `versionNumber` input, so give `versionNumber` without a leading `v` (otherwise the tag carries it); the shared workflow normalizes `version` itself (strips a leading `v`), but not a caller-built `release-tag`.

To validate a new caller without credentials, add `dry-run: true` under `with:` and dispatch it once; the packed `.nupkg` is uploaded as a run artifact.

#### Per-repository values

| Repository | `project` | `openapi-project` | Notes |
| --- | --- | --- | --- |
| alloy.api | `Alloy.Api.Client/Alloy.Api.Client.csproj` | `Alloy.Api` | Set `nswag.json` `runtime` to `Net100`, bump `nswag` to 14.x in the client `package.json` (commit a `package-lock.json`), bump the client's `System.Text.Json` to 10.0.0 (NSwag 14 emits `JsonStringEnumConverter<T>`), and bump `swashbuckle.aspnetcore.cli` in `Alloy.Api/.config/dotnet-tools.json` from 6.8.1 to the API's Swashbuckle version (10.1.0). |
| blueprint.api | `Blueprint.Api.Client/Blueprint.Api.Client.csproj` | `Blueprint.Api` | Same `nswag.json` runtime / `nswag` 14.x changes as alloy.api (`System.Text.Json` is already 10.0.0 via `Directory.Packages.props`). The repository has no `dotnet-tools.json`: add one (root or `Blueprint.Api/.config/`) with `swashbuckle.aspnetcore.cli` at the API's Swashbuckle version (10.0.1). |
| cite.api | `Cite.Api.Client/Cite.Api.Client.csproj` | `Cite.Api` | |
| gallery.api | `Gallery.Api.Client/Gallery.Api.Client.csproj` | `Gallery.Api` | |
| steamfitter.api | `Steamfitter.Api.Client/Steamfitter.Api.Client.csproj` | `Steamfitter.Api` | |
| player.api | `Player.Api.Client/Player.Api.Client.csproj` | `Player.Api` | |
| caster.api | `src/Caster.Api.Client/Caster.Api.Client.csproj` | `src/Caster.Api` | |
| vm.api | `src/Player.Vm.Api.Client/Player.Vm.Api.Client.csproj` | `src/Player.Vm.Api` | |
| topomojo | `src/TopoMojo.Api.Client/TopoMojo.Api.Client.csproj` | `src/TopoMojo.Api` | Also `openapi-output: openapi.json` and `dotnet-version: "10.0.x"`; add a client `package.json` declaring `nswag`. |

#### Trusted publishing

nuget.org trusted publishing cannot run inside this reusable workflow: nuget.org requires the OIDC token's `job_workflow_ref` to be a workflow file in the publishing repository, and this workflow's job always carries its own (`cmu-sei/Crucible-Github-Actions/.github/workflows/nuget-release.yaml@...`). With `auth-mode: trusted` the workflow therefore stops after the artifact upload, and the caller publishes from a job of its own with the [NuGet Publish](#nuget-publish) action; see its example for the complete caller and the nuget.org policy settings.

The short-lived key carries the scopes selected on the policy, so with `unlist: true` the action unlists with it too and no `NUGET_APIKEY_UNLIST` is needed. [NuGet Relist](#nuget-relist) is a reusable workflow and hits the same `job_workflow_ref` restriction, so it still uses `NUGET_APIKEY_UNLIST`.

### NuGet Relist

`.github/workflows/nuget-relist.yaml` is a `workflow_call` reusable workflow that re-lists a previously unlisted package version on nuget.org. It pairs with `nuget-release.yaml` `unlist: true`: API client packages are pushed unlisted, then listed once the matching API release ships. It validates `package-id` and `version` (same SemVer rule as NuGet Release) before calling nuget.org. There is no dry-run: the call needs the unlist-scoped key.

#### Inputs

| Name | Required | Description |
| --- | --- | --- |
| `package-id` | ✅ | NuGet package id, e.g. `Alloy.Api.Client`. |
| `version` | ✅ | Version to re-list (SemVer; a leading `v` is stripped). |

#### Secrets

| Name | Required | Description |
| --- | --- | --- |
| `NUGET_APIKEY_UNLIST` | ✅ | nuget.org key with unlist scope. |

#### Required Permissions

None: the workflow declares `permissions: {}` and talks only to nuget.org.

#### Example Usage

API repository (`.github/workflows/list-package.yml`):

```yaml
name: List Client Package

on:
  workflow_dispatch:
    inputs:
      clientVersion:
        description: "Version of the Client package"
        required: true

permissions: {}

jobs:
  relist:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/nuget-relist.yaml@nuget-v1
    with:
      package-id: Alloy.Api.Client
      version: ${{ inputs.clientVersion }}
    secrets:
      NUGET_APIKEY_UNLIST: ${{ secrets.NUGET_APIKEY_UNLIST }}
```

### npm Release

`.github/workflows/npm-release.yaml` is a `workflow_call` reusable workflow that publishes an npm package for Crucible libraries (Crucible.Common.Ui, console-forge). One job validates the inputs, sets the version in each listed `package.json` (`npm version --no-git-tag-version`), runs the caller's build command, optionally commits the version bump back to the triggering branch, and runs `npm publish` (with `--access public`, the dist-tag if given, and `--provenance` by default).

Inputs are passed to scripts through environment variables only, and the version is validated as SemVer before anything else runs (a leading `v` is stripped, so release tag names can be passed directly; build metadata such as `+build.5` is rejected because `npm version` strips it, so the `{version}` path and commit message would not match). `dry-run: true` validates a caller end to end without publishing: the version commit is skipped, `npm publish --dry-run` prints the tarball contents, and no `NPM_TOKEN` is needed.

Runs share the concurrency group `npm-release-<repository>` with `cancel-in-progress: false`, but GitHub still cancels an older *pending* run when a newer one queues in the same group, so queue releases one at a time.

#### Inputs

| Name | Required | Description | Default |
| --- | --- | --- | --- |
| `version` | ✅ | Package version (SemVer). A leading `v` is stripped. | |
| `dist-tag` |  | npm dist-tag, e.g. `next` or `rc`. Required for prerelease versions (`X.Y.Z-…`): npm refuses to publish them without `--tag`, so the workflow fails at validation instead. Must match `^[a-z][a-z0-9._-]*$`. | `""` |
| `version-dirs` |  | Newline-separated directories whose `package.json` gets the version (root first). | `.` |
| `build-command` |  | Shell command that installs dependencies and builds the package. | `npm ci && npm run build` |
| `publish-path` | ✅ | Directory or `.tgz` to publish. `{version}` is replaced with the version. A relative path is given a `./` prefix (npm would otherwise read a bare `dist/pkg` as a GitHub `owner/repo` shorthand). | |
| `commit-version` |  | Commit the `package.json`/`package-lock.json` bump back to the triggering branch (needs `contents: write`). Requires a branch ref (`workflow_dispatch` or `push` on a branch); on a tag, release or pull request run the workflow fails at validation (unless `dry-run`). | `false` |
| `provenance` |  | Publish with npm provenance (needs `id-token: write`). | `true` |
| `node-version` |  | Node.js version for `actions/setup-node`. | `24` |
| `auth-mode` |  | `api-key` (publish with the `NPM_TOKEN` secret) or `trusted` (npm trusted publishing). | `api-key` |
| `dry-run` |  | Run `npm publish --dry-run` and skip the version commit. | `false` |

#### Secrets

| Name | Required | Description |
| --- | --- | --- |
| `NPM_TOKEN` | With `auth-mode: api-key` (except in `dry-run`) | npm automation/granular token. Crucible repositories pass their existing `NPM_APIKEY` secret. |

#### Required Permissions

The shared workflow declares no permissions block, so its job inherits the calling job's grant (a called workflow that declares more than its caller grants fails to start, which would break read-only callers). The calling job grants only what it uses: `contents: read` (or `contents: write` with `commit-version: true`) plus `id-token: write` when `provenance` is `true` or `auth-mode` is `trusted`.

#### Example Usage

Crucible.Common.Ui (manual dispatch, version bump committed back to the branch):

```yaml
on:
  workflow_dispatch:
    inputs:
      version:
        description: "Version of the Client package"
        required: true
      tag:
        description: "npm dist-tag (required for prerelease versions, e.g. next, rc)"
        required: false

permissions: {}

jobs:
  release:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/npm-release.yaml@npm-v1
    permissions:
      contents: write          # commit-version pushes the bump to the branch
      id-token: write          # npm provenance
    with:
      version: ${{ inputs.version }}
      dist-tag: ${{ inputs.tag }}
      version-dirs: |
        .
        projects/@crucible-common
      build-command: npm install && npm run pack
      publish-path: dist/@crucible-common/cmusei-crucible-common-{version}.tgz
      commit-version: true
    secrets:
      NPM_TOKEN: ${{ secrets.NPM_APIKEY }}
```

console-forge (publish on a GitHub Release, no commit back):

```yaml
on:
  release:
    types: [published]

permissions: {}

jobs:
  publish:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/npm-release.yaml@npm-v1
    permissions:
      contents: read           # no version commit back to main
      id-token: write          # npm provenance
    with:
      version: ${{ github.event.release.tag_name }}
      dist-tag: ${{ github.event.release.prerelease && 'next' || '' }}
      version-dirs: projects/console-forge   # the library's package.json; the root one is a 0.0.0 shell
      build-command: npm ci && (cd projects/console-forge && npm ci) && npm run build
      publish-path: ./dist/console-forge     # adjust to the package's build output (ng-package.json `dest`)
    secrets:
      NPM_TOKEN: ${{ secrets.NPM_APIKEY }}
```

#### Provenance vs. trusted publishing

Provenance and trusted publishing are different things. **Provenance** (`--provenance`) attaches a signed attestation linking the published package to the workflow run that built it; it uses the job's OIDC token (`id-token: write`) but the publish itself is still authenticated with `NPM_TOKEN`. **Trusted publishing** replaces `NPM_TOKEN` with OIDC authentication against a trusted-publisher configuration on npmjs.com. Callers use `auth-mode: api-key` today; switching to `auth-mode: trusted` (and dropping the `NPM_TOKEN` secret) is a later phase, once each package has a trusted publisher configured.

### .NET Build and Test

`.github/workflows/dotnet-test.yaml` is a `workflow_call` reusable workflow that builds an API repository and runs its xUnit v3 test project against PostgreSQL (the shared Crucible API test harness, which starts PostgreSQL itself through Testcontainers).

One job restores, builds and tests, then checks the log for the harness's `[<assembly>] database provider: PostgreSQL` banner (so a harness change cannot silently stop exercising PostgreSQL) and uploads the TRX results as an artifact (`test-results` unless `artifact-name` says otherwise), also when tests fail.

**Test runner.** The workflow reads `test.runner` from the repository's `global.json`, the same setting `dotnet test` reads on the .NET 10 SDK, so CI and local runs always agree:

| `global.json` | How the tests run |
| --- | --- |
| no `test` section (the default), or `"runner": "VSTest"` | `dotnet test` through the VSTest bridge. |
| `"test": { "runner": "Microsoft.Testing.Platform" }` | The test project runs as a Microsoft.Testing.Platform app (`dotnet run`), built with `UseMicrosoftTestingPlatformRunner=true`. Required by xunit.v3 4 and later on the .NET 10 SDK. |

`dotnet run` is used rather than `dotnet test` for Microsoft.Testing.Platform because `dotnet test` does not forward the test app's console or xUnit diagnostic messages, so the banner would never reach the log. Either way the results land in `<test-project>/TestResults/test-results.trx`.

Runs share the concurrency group `dotnet-test-<repository>-<workflow>-<ref>-<test-project>` with `cancel-in-progress: true`, so a newer push supersedes a run still in flight, while a caller with one job per test project runs them side by side. Give each of those jobs its own `artifact-name`: otherwise the run keeps one `test-results` artifact per job, which the run page and `gh run download -n` cannot tell apart.

#### Inputs

| Name | Required | Description | Default |
| --- | --- | --- | --- |
| `test-project` | ✅ | Test project directory, relative to the repository root (e.g. `Example.Api.Tests`, `src/Example.Api.Tests`). | |
| `test-assembly` |  | Assembly name the PostgreSQL banner names. | `test-project` directory name |
| `build-project` |  | Project or solution to restore and build, relative to the repository root. Set it to the test project when the solution contains a project that can't build from a clean checkout. | `""` (the repository root) |
| `expect-postgres` |  | Fail unless the log shows the PostgreSQL banner. | `true` |
| `dotnet-version` |  | SDK to install when the repository has no `global.json` (e.g. `10.0.x`). Leave empty to use `global.json`. | `""` |
| `artifact-name` |  | Name of the TRX results artifact: letters, digits, `.`, `_` and `-`, starting with a letter, digit or `_`. Set a distinct one in each job when the caller runs the workflow for several test projects. | `test-results` |
| `timeout-minutes` |  | Job timeout. | `30` |

#### Required Permissions

The shared workflow declares no permissions block, so its job inherits the calling job's grant. The calling job grants `contents: read`.

#### Example Usage

```yaml
name: Build and Test

on:
  pull_request:
  push:
    branches: [main]

permissions: {}

jobs:
  build-and-test:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/dotnet-test.yaml@dotnet-test-v1
    permissions:
      contents: read
    with:
      test-project: Example.Api.Tests
```

The status-check context is `<caller job id> / Build and Test`, here `build-and-test / Build and Test`.

### npm Build and Test

`.github/workflows/npm-test.yaml` is a `workflow_call` reusable workflow that installs, tests and optionally lints, checks the formatting of and builds a UI repository (Angular apps built with npm). One job sets up Node with the npm cache, runs the install command, the lint command (if set), the format command (if set), the test command, and the build command (if set), then uploads the coverage report as the `coverage` artifact, also when tests fail.

Lint and format check are separate steps, so the failed step's name shows which one failed. A lint failure stops the job before the format check: fixing the lint changes the code, so the format check would have to run again anyway.

Commands are run with `bash -euo pipefail -c`, so a failing command fails the job. Coverage thresholds belong to the test runner (for example `coverageThresholds` in `angular.json`); the workflow only uploads the report.

Runs share the concurrency group `npm-test-<repository>-<workflow>-<ref>` with `cancel-in-progress: true`, so a newer push supersedes a run still in flight.

#### Inputs

| Name | Required | Description | Default |
| --- | --- | --- | --- |
| `node-version` |  | Node.js version for `actions/setup-node` (`24`, `24.11`, `24.11.1`). Match the node image in the repository's Dockerfile. | `24` |
| `install-command` |  | Installs dependencies. | `npm ci` |
| `test-command` |  | Runs the tests once (no watch mode). | `npm run test:coverage` |
| `lint-command` |  | Lints before the tests, e.g. `npm run lint`. Empty skips the step. | `""` |
| `format-command` |  | Checks formatting after the lint, e.g. `npm run format:check` (`prettier --check .`). The step also fails if tracked files changed, so a command that rewrites files (`prettier --write .`) can't pass. Empty skips the step. | `""` |
| `build-command` |  | Builds after the tests, e.g. `npx ng build --configuration production`. Empty skips the step. | `""` |
| `coverage-path` |  | Coverage directory uploaded as the `coverage` artifact. Empty skips the upload. | `coverage` |
| `timeout-minutes` |  | Job timeout. | `20` |

#### Required Permissions

The shared workflow declares no permissions block, so its job inherits the calling job's grant. The calling job grants `contents: read`.

#### Example Usage

```yaml
name: Build Test

on:
  pull_request:
    branches: [main]
  push:
    branches: [main]

permissions: {}

jobs:
  build-test:
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/npm-test.yaml@npm-test-v1
    permissions:
      contents: read
    with:
      node-version: "24"
      lint-command: npm run lint
      format-command: npm run format:check
      build-command: npx ng build --configuration production
```

The status-check context is `<caller job id> / Build and Test`, here `build-test / Build and Test`.

### Dependabot Auto-merge

`.github/workflows/dependabot-auto-merge.yaml` is a `workflow_call` reusable workflow that approves and queues auto-merge for Dependabot updates up to the `update-types` input: **patch** updates by default, or patch and minor (`minor`), or every semver update (`all`). Anything larger is left for a person, and so is an update with no semver update type. It acts only on pull requests opened by `dependabot[bot]` in `cmu-sei` repositories, reads the update type from Dependabot's own metadata (`dependabot/fetch-metadata`), and never checks out code. For a grouped pull request the update type is the group's largest bump, so with the default a group that contains any minor update is left for review.

Keep the default unless the repository's required checks would catch a bad major update. `all` suits a repository such as a documentation site, where a strict build checks the whole product; hold back a dependency whose majors need a person with an `ignore` rule in `dependabot.yml`.

The approval and merge use one of two tokens (`token` input):

| `token` | Token | Caller grants | Notes |
| --- | --- | --- | --- |
| `github-token` (default) | the caller's `GITHUB_TOKEN` | `contents: write`, `pull-requests: write` | The repository must allow GitHub Actions to create and approve pull requests. Merges made with `GITHUB_TOKEN` do not trigger `push` workflows. |
| `app` | minted from the org's `crucible-ci` GitHub App, narrowed to contents and pull requests | `contents: read`, `pull-requests: read` | Merges trigger `push` workflows. Needs the App installed and `CRUCIBLE_HELM_UPDATE_CLIENT_ID` / `CRUCIBLE_HELM_UPDATE_PRIVATE_KEY` passed as secrets; runs for Dependabot pull requests receive **Dependabot** secrets, not Actions secrets. |

Repository settings, configured in this order:

1. Required status checks on `main` (the repository's build/test check and its `codeql / Analyze (<lang>)` checks), so auto-merge waits for CI.
2. "Allow auto-merge" enabled.

Configure the required status checks **before** enabling auto-merge: otherwise the approval satisfies the one-review rule and a patch update can merge before CI finishes. With auto-merge disabled, the merge step fails on purpose so the misconfiguration is visible.

This workflow approves and merges with write access in every calling repository, and a floating tag carries a change to all of them at once. Treat a change to its behaviour as a minor release (`[release:minor]`), and keep `tests/dependabot-auto-merge.test.sh` covering the update-type and author gates.

#### Inputs

| Name | Required | Description | Default |
| --- | --- | --- | --- |
| `token` |  | `github-token` or `app` (see above). | `github-token` |
| `merge-method` |  | `squash`, `merge` or `rebase`. | `squash` |
| `update-types` |  | Largest update type to approve and merge: `patch`, `minor` (patch and minor) or `all` (patch, minor and major). | `patch` |

#### Secrets

| Name | Required | Description |
| --- | --- | --- |
| `CRUCIBLE_HELM_UPDATE_CLIENT_ID` | With `token: app` | crucible-ci App client ID. |
| `CRUCIBLE_HELM_UPDATE_PRIVATE_KEY` | With `token: app` | crucible-ci App private key. |

#### Example Usage

`.github/workflows/dependabot-pr-merge.yml`:

```yaml
name: Dependabot auto-merge

on:
  pull_request:
    types: [opened, synchronize, reopened]

permissions: {}

jobs:
  automerge:
    if: github.event.pull_request.user.login == 'dependabot[bot]'
    uses: cmu-sei/Crucible-Github-Actions/.github/workflows/dependabot-auto-merge.yaml@dependabot-auto-merge-v1
    permissions:
      contents: write
      pull-requests: write
```

The job-level `if` keeps the workflow from starting a runner for other pull requests.

## Continuous integration

`.github/workflows/ci.yaml` runs on every pull request and on pushes to `main`: `actionlint` (pinned, checksum-verified, with shellcheck) over all workflows (composite `action.yaml` files are not linted by actionlint), every `tests/*.test.sh` (the shell logic of the shared CodeQL plan job, the NuGet and npm workflows' and the NuGet Publish action's input validation, the .NET build-and-test workflow's input validation and test-runner detection, the npm build-and-test workflow's input validation, the Dependabot auto-merge workflow's input validation and gates, and the Update Helm Chart action's skip gate), and the `actions/update-helm-chart` pytest suite. The `CodeQL` workflow (`.github/workflows/codeql-analysis.yml`) additionally scans this repository's Python and Actions code.

The `main` ruleset should list these required status-check contexts, exactly as written: `actionlint`, `codeql-plan-tests`, `update-helm-chart-tests`, `codeql / Plan languages`, `codeql / Analyze (python)`, `codeql / Analyze (actions)`. A status-check context is the job name, not `<workflow> / <job>` (the UI prefixes the workflow name only for grouping); for the CodeQL self-scan, which calls a reusable workflow, the context is `<caller job id> / <called job name>`.

## Dependabot

`.github/dependabot.yml` checks the GitHub Actions used by the workflows and composite actions weekly and groups all updates into one pull request.

`.github/workflows/dependabot-pr-merge.yaml` runs [Dependabot Auto-merge](#dependabot-auto-merge) for this repository's own Dependabot pull requests, calling the copy in the same commit (`./.github/workflows/dependabot-auto-merge.yaml`) with `token: app`. This repository uses the App token because a merge has to trigger **Auto release** on `push`, which a `GITHUB_TOKEN` merge would not. This requires:

- The `crucible-ci` App installed on this repository (Contents and Pull requests read/write).
- `CRUCIBLE_HELM_UPDATE_CLIENT_ID` and `CRUCIBLE_HELM_UPDATE_PRIVATE_KEY` available as **Dependabot** secrets for this repository (Settings → Secrets and variables → Dependabot, or org-level Dependabot secrets scoped to this repository). If they are missing, the workflow fails with an explicit error before minting a token.
- The required status checks listed in [Continuous integration](#continuous-integration), configured before "Allow auto-merge".

Auto-merged bumps are released by **Auto release** on the resulting push to `main`, which cuts a patch release for each affected family (see [Releasing](#releasing)).

## Releasing

Each action family in this repository is versioned independently. Releases are tagged per family:

| Family | Contents | Tag example |
| --- | --- | --- |
| `docker` | `.github/workflows/docker-build.yaml` | `docker-v1.1.7` |
| `header` | Header Check composite action | `header-v1.0.1` |
| `update-helm-chart` | Update Helm Chart composite action | `update-helm-chart-v3.2.0` |
| `codeql` | `.github/workflows/codeql.yaml` | `codeql-v1.0.0` |
| `nuget` | `.github/workflows/nuget-release.yaml`, `nuget-relist.yaml`, NuGet Publish composite action | `nuget-v1.0.0` |
| `npm` | `.github/workflows/npm-release.yaml` | `npm-v1.0.0` |
| `dotnet-test` | `.github/workflows/dotnet-test.yaml` | `dotnet-test-v1.0.0` |
| `npm-test` | `.github/workflows/npm-test.yaml` | `npm-test-v1.0.0` |
| `dependabot-auto-merge` | `.github/workflows/dependabot-auto-merge.yaml` | `dependabot-auto-merge-v1.0.0` |

Pre-existing `update-helm-chart` release tags used two segments (for example `update-helm-chart-v3.1`); new releases use three (`X.Y.Z`).

Every release produces three tags, all pointing at the same commit:

- `<family>-vX.Y.Z` — annotated release tag, never moved by this workflow (a GitHub Release is published for it).
- `<family>-vX.Y` — floating minor tag, force-moved to the latest patch.
- `<family>-vX` — floating major tag, force-moved to the latest minor/patch.

Consumers should pin the floating major tag (for example `@docker-v1`) so they pick up fixes automatically, and only change their reference for a new major version.

Merging to `main` automatically cuts the next release for every family whose files changed since its latest `<family>-vX.Y.Z` tag (the **Auto release** workflow, `.github/workflows/auto-release.yaml`); families without a release tag yet are skipped. A manual **Auto release** dispatch with `dry-run` reports what would be released without cutting anything.

### Choosing the version bump

By default a merge to `main` cuts a PATCH release for each changed family. To cut a minor or major release instead, include `[release:minor]` or `[release:major]` in the PR title (or in any commit message in the PR); squash merges carry the PR title into the merge commit. `[release:skip]` holds the release for a manual `Cut release` dispatch, for example to coordinate several PRs into one release.

| Marker | Release from `1.4.2` |
| --- | --- |
| `[release:minor]` | `1.5.0` |
| `[release:major]` | `2.0.0` |
| `[release:skip]` | none |

Markers are case-insensitive and only count on commits that touch the family's files. When several PRs are merged before the workflow runs (for example while a previous run is still in progress), the highest bump wins, and `[release:skip]` wins over all.

To release a specific version by hand (for example after a `[release:skip]`), dispatch the **Cut release** workflow (`.github/workflows/cut-release.yaml`):

```bash
gh workflow run cut-release.yaml -R cmu-sei/Crucible-Github-Actions -f family=<family> -f version=X.Y.Z
```

Releases are cut from `main` only: the workflow tags the current head of `main` and fails if dispatched from any other ref. It also refuses to run if `<family>-vX.Y.Z` already exists or if the version is not `X.Y.Z`. The Release notes are generated from the previous `<family>-vX.Y.Z` tag of the same family, so other families' changes are not listed.
