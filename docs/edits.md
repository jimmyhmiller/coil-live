# What can I change?

Start the [counter](../README.md#install). In a second terminal, from `coil-live`, build the client and move into the directory where the counter is running.

```sh
(cd tools/live && coil build)
cd examples/counter
live=../../tools/live/build/debug/live
"$live" eval '(step 100)' counter.main
```

The last argument is the name in the file's `(module …)` form. The client finds the program by looking for `.nrepl-port` in the current directory or a parent.

## Change a function

```sh
"$live" eval '(defn step [(n i64)] (-> i64) (+ n 5))' counter.main
"$live" eval '(step 100)' counter.main
```

The first command changes the running counter. The second prints `105`. Neither edits the source file. If you restart now, you get the version on disk.

When only the body changes, the next call goes to the new implementation. A call already in progress can finish the old one. If you change a signature, Live checks the affected callers. A caller that no longer type checks can pause. A thread that calls it waits until you submit a version that type checks. The rest of the program can keep running.

## Adding a field

Make a player with a score of seven. Then change the score to 42. These commands use the very same process as the counter.

```sh
"$live" eval '(import "coil.var" :use [Var var-static])' counter.main
"$live" eval '(defstruct Player [(score i64)])' counter.main
"$live" eval '(def player (var-static Player (Player :score 7)))' counter.main
"$live" eval '(set player (Player :score 42))' counter.main
"$live" eval '(.score (get player))' counter.main
```

Give the player a level.

```sh
"$live" eval '(defstruct Player [(score i64) (level i64)])' counter.main
```

Live refuses this edit. What level should the player we already have be? Give the field a default and send the definition again.

```sh
"$live" eval '(defstruct Player [(score i64) (level i64 :default 1)])' counter.main
"$live" eval '(.score (get player))' counter.main
"$live" eval '(.level (get player))' counter.main
```

The last two commands print `42` and `1`. If we had restarted, we'd have lost that score. Live preserved the field we kept and used the default for the new one.

## Save related changes together

Normally, the development profile follows your files. It can accept the definitions that compile and leave others pending. For a change that needs several saves, run `"$live" hold` before you start. Save your files and then run `"$live" land`. If the changes can't go in together, the program keeps running the previous version. Fix the problem and try `land` again.

- `"$live" sync` checks for changes on disk now. It also reports definitions you've sent from the REPL that aren't in the files.
- `coil check --profile live` uses `live.check` to point out differences between a running program and the files you're checking.
- `LIVE_WATCH=0 ./counter` starts the example with automatic file watching off. You can still use `eval` and `sync`.
- `"$live" help` lists the client commands. The [Emacs client](../editor/emacs/README.md) can send a form straight from a buffer.

## If an edit doesn't take effect

**The client can't find the program.** Run it from the directory where you launched the executable or a subdirectory. Check that the process is still running. The development profile prints the nREPL port at startup.

**The program reports `state-unavailable`.** Build the executable and state together. For `./counter` the default path is `./counter.state`. You can set `LIVE_STATE` to the path of that build's state file.

**The edit waits.** Keep each `live/steady` region short. The example puts it inside the loop. Leave the region before waiting for input, or use `live/blocking` for a blocking operation that doesn't call live code. Keep long-lived values whose layout can change in storage Live can update, like the player's `Var` above.

## Combining metaprograms

By default Live makes the application's modules editable. To pick a smaller set, import `live` and write `(live/only app.core app.host)` at the top level of the initial program, using your own module names. This selects what to transform. The project still decides who can submit changes and which ones to accept.

[The Live and Safe example](https://github.com/jimmyhmiller/meta-meta-coil/tree/main/examples/live-safe) makes both an app and its host editable. The checker uses [live.interop](../src/live/interop.coil) to find the actual implementation produced by Live, even if the wrapper and the implementation print with the same name.

## Testing Live

From the root of `coil-live`, run `python3 tests/run.py`. It builds the client and a temporary copy of the counter, saves good and bad edits, changes a stored player and checks the release build. It leaves your example files alone.
