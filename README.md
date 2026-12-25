# Onboarding Workflow Marketplace

Keyboard-shortcut workflows for
[linux-onboarding](https://github.com/DeepanshuPratik/Linux_Onboarding),
organised by desktop environment.

A **workflow** is a titled sequence of shortcuts the app walks a user through,
one key at a time: it shows the shortcut, waits for the user to press it, and
then performs the action so they see what it does. This repository is where
workflows other people can install come from.

**→ [Browse the catalogue](https://deepanshupratik.github.io/onboarding-marketplace/)**

## What lands on your machine

Nothing, until you ask for it. The app never downloads, fetches or runs
anything — its `+` tile opens this repository's site in your browser and quits.
Installing is something you do, having read the files.

That matters more than it sounds. A workflow's `key_id` becomes a `bindsym`
line the app writes into your window-manager config, so a workflow is not inert
data. It is why every pull request here is merged by a human, and why CI is as
strict as it is.

## Layout

```
workflows/<desktop-id>/<workflow-id>/<workflow-id>.json
workflows/<desktop-id>/<workflow-id>/assets/*.png
```

For example:

```
workflows/gnome/getting-around/getting-around.json
workflows/gnome/getting-around/assets/app-grid.png
```

It is deliberately the same shape as what ends up in
`~/.config/linux-onboarding/<desktop-id>/`, so what you see here is
what you get on disk.

- **`<desktop-id>`** is the normalised `XDG_CURRENT_DESKTOP` the app keys
  workflows by: `gnome`, `kde`, `regolith`, `sway`, `default`.
- **`<workflow-id>`** is the folder name, and it is what someone types to
  install this workflow. The JSON file carries the same name, so "this
  workflow" is never ambiguous.
- **One workflow per file.** The schema has a `workflows` array — a file could
  hold several, and here it may not. CI enforces it.
- **Assets are optional**, live in `assets/`, are referenced only as
  `assets/name.png`, and are capped: 8 images per workflow, 600 KB each.
  Everything in a git repository is cloned by everyone, forever.

## Submitting a workflow

The site's form builds the JSON for you and opens a pull request through your
own GitHub account — it holds no credentials and asks for none.

By hand is fine too: copy an existing workflow folder, edit it, and open a pull
request. Before you do, run the checks locally:

```bash
pip install jsonschema
python3 ci/validate.py
```

Then, if you have the app built, let it check your `key_id`s the way CI will:

```bash
mkdir -p /tmp/stage/linux-onboarding/gnome
cp workflows/gnome/*/*.json /tmp/stage/linux-onboarding/gnome/
XDG_CONFIG_HOME=/tmp/stage XDG_CURRENT_DESKTOP=gnome \
  linux-onboarding --check-workflows
```

Leave `index.json` alone. It is the generated list that the catalogue and the
install script read, and CI refreshes it on `main` after your pull request is
merged.

### What CI refuses

- JSON that does not match [the schema](schema/workflow.schema.json), or does
  not declare `"version": 1`
- more than one workflow in a file
- a file whose name does not match its folder, or a stray file in a workflow
  folder
- an `image` that is not a relative path under `assets/`, or that names a file
  which is not there — and an image in `assets/` that nothing references
- a `desktop` field that disagrees with the folder it sits in
- **a `key_id` the app itself will not accept** — checked by building the app in
  CI and running its own validator, rather than by reimplementing its parser
  here where the two would drift apart

### What CI cannot check

Whether a workflow is **honest**. Nothing automated can tell that "Open a
terminal" really is that desktop's terminal shortcut, or that a description
matches what the key does. A person reads every pull request before it merges.
That will stay true until the review queue actually hurts, and the answer then
will be trusted publishers rather than merging unread.

## Installing

The catalogue gives you the exact command for each workflow:

```bash
linux-onboarding-install gnome getting-around
```

By hand, from a clone of this repository:

```bash
mkdir -p ~/.config/linux-onboarding/gnome
cp -r workflows/gnome/getting-around ~/.config/linux-onboarding/gnome/
linux-onboarding --check-workflows
```

The workflow appears in the app's catalogue next to the built-in ones on the
next launch.

## Licence

Workflows are documentation about your own desktop's defaults. By opening a
pull request you agree to your contribution being distributed under the same
terms as this repository.
