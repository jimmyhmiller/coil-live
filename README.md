# Live Coil

> **Experimental.** If an edit doesn't work the way you'd expect, please [file an issue](https://github.com/jimmyhmiller/coil-live/issues).

One of the things I like about programming in a Lisp is being able to change a function while the program is running. I wanted to be able to do that in [Coil](https://github.com/jimmyhmiller/coil) too.

Here's a program that counts.

```clojure
(module counter.main)
(import "live.api" :as live)
(import "coil.time" :as time)

(defn step [(n i64)] (-> i64)
  (+ n 1))

(defn* main [] (-> i64)
  (let [(mut n) 0
        delay (match (time/Duration::millis 500)
                (Ok [d] d)
                (Err [_] (panic "bad delay")))]
    (loop
      (live/steady
        (set! n (step n))
        (println "{}" n))
      (time/sleep delay)))
  0)
```

Say it's printed `1`, `2`, `3` and you've decided this is going to take a while. Change `(+ n 1)` to `(+ n 10)` and save the file. If the change takes effect just after `3`, the next numbers are `13`, `23`, `33`.

What's interesting here is how little happened to `main`. It's still in the same loop, with the same `n`. Live Coil is a metaprogram written in Coil that changes how calls to `step` are compiled. The next time around the loop we call the new version.

You can take this quite a bit further. You can even [add a field to a struct](docs/edits.md#adding-a-field) while the program is running and keep the values you already have.

## Install

Start with a [recent build of Coil](https://github.com/jimmyhmiller/meta-meta-coil/blob/main/docs/toolchain.md). The 0.1.0 release predates the compiler APIs Live uses. If you've already cloned `meta-meta-coil` for Safe Coil, skip the first line and clone `coil-live` beside it.

```sh
git clone https://github.com/jimmyhmiller/meta-meta-coil.git
git clone https://github.com/jimmyhmiller/coil-live.git
cd coil-live/examples/counter
coil build --profile live -o counter --emit-state counter.state
./counter
```

Leave it running, open [src/main.coil](examples/counter/src/main.coil) in your favorite editor and change `(+ n 1)` to `(+ n 10)`. When you save, you'll see `live: sync ((redefined step))` in the terminal.

Now try `(+ n missing)`. You'll get a compiler error and the counter will keep going up by ten. Fix it and save again. You can stop the program with Ctrl-C.

## Using it in your project

Put the following in your `Coil.toml`. Adjust the path to point at your copy of `coil-live` and keep `meta-meta-coil` next to it.

```toml
[dependencies]
live = { path = "../coil-live" }

[profile.live]
inherits = "debug"
use = ["live", "live.nrepl", "live.check"]
```

Add `(import "live.api" :as live)` to the module with your loop. You get to decide where edits take effect. In a game, for instance, you probably want to finish drawing a frame with the same version of the code you started it with.

- Put one frame inside `live/steady`. An edit can take effect between frames. That's why the counter sleeps outside `steady`.
- If you have to wait *inside* a frame, wrap that call in `live/blocking` so a function edit can go through. The call mustn't call back into your live code.
- `defn*` leaves `main` alone. Use ordinary `defn` for functions you want to edit.

Build with `--profile live` and `--emit-state` as above. If you name your executable `game`, name the state file `game.state` and put it beside the executable. They're a pair. Rebuild them together.

When you're ready to ship, run `coil build --release`. With this setup the bodies of `steady` and `blocking` run as written, and your program ships without the file watcher, compiler or REPL.

## REPL

The live profile starts an nREPL server on loopback and writes its port to `.nrepl-port`. You can use [Emacs](editor/emacs/README.md) or the included command line client. While the counter is running, open another terminal in `coil-live` with the same `coil` on your path.

```sh
(cd tools/live && coil build)
cd examples/counter
../../tools/live/build/debug/live eval '(step 100)' counter.main
```

If you're still adding ten, this prints `110`. You can send a new definition the same way. Remember to save it in the file if you want it the next time you start the program.

[More about live edits](docs/edits.md) · [Combining Live and Safe Coil](https://github.com/jimmyhmiller/meta-meta-coil/tree/main/examples/live-safe)
