"""
tinybench.py -- one small, boring, repeatable pretraining program for tiny models.

  prep     freeze a dataset: split, tokenizer, hashes. Do this ONCE per dataset.
  train    train a preset size on a frozen dataset, for one or more seeds.
  compare  table of results, mean and spread across seeds.
  sample   talk to a checkpoint.
  test     grade a checkpoint on the SEALED test set (every opening is logged).

The rule that makes it a baseline: change ONE thing between runs. Everything
that affects a result is written to that run's manifest.json.

Why bits per character (bpc)? Raw loss is "per token", so it changes when the
tokenizer changes. bpc divides the same total by the characters in the text, so
models with different tokenizers can be compared on the same text. Lower is better.
"""
import argparse, csv, hashlib, json, math, os, pathlib, random, re, shutil, stat, sys, tempfile, time
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")   # needed for repeatable GPU math
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

VERSION = "0.1"
HERE = pathlib.Path(__file__).resolve().parent      # app/, where the code lives
ROOT = HERE.parent                                   # the classroom's top folder, where your things are kept
DATA, RUNS = ROOT / "data", ROOT / "runs"
RESULTS, TESTLOG = ROOT / "results.csv", ROOT / "test_ledger.csv"
from run_logger import RunLogger          # the classroom's own copy, next to this file

# Where Hugging Face downloads go (2026-12-24). Normally Hugging Face's own default folder. To use another one,
# put {"hf_cache": "D:\\somewhere"} in local_settings.json next to this file. That file is never uploaded.
_LOCAL = ROOT / "local_settings.json"
HF_CACHE = json.loads(_LOCAL.read_text(encoding="utf-8")).get("hf_cache") if _LOCAL.exists() else None
# The exact TinyStories the classroom was built and tested with. Pinned, so everyone gets the same stories.
TINYSTORIES_REPO, TINYSTORIES_REV = "roneneldan/TinyStories", "f54c09fd23315a6f9c86f9dc80f725de7d8f9c64"
END = "<|end|>"                       # goes between documents; always token id 0

# Sizes. Parameter counts are for vocab 2048 and context 256.
PRESETS = {
    "350k": dict(n_layer=4, n_head=4, n_embd=64),
    "650k": dict(n_layer=4, n_head=4, n_embd=96),
    "1m":   dict(n_layer=4, n_head=4, n_embd=128),
    "4m":   dict(n_layer=4, n_head=4, n_embd=256),
    "11m":  dict(n_layer=6, n_head=6, n_embd=384),
}
# The fixed recipe. Overriding any of these makes it an experiment, not a baseline.
RECIPE = dict(block_size=256, batch_size=64, steps=3000, lr=1e-3, min_lr=1e-4,
              warmup=100, weight_decay=0.1, beta1=0.9, beta2=0.99, grad_clip=1.0,
              dropout=0.0, eval_every=250)
PROMPTS = ["Once upon a time, there was a little dog",
           "Lily was sad because",
           "The little lantern"]
# Jenn's rule: no reasoning traces in the training data. This catches tagged traces
# only. It can NOT recognise untagged step-by-step reasoning, so still read samples.
TRACE_MARKS = ["<think>", "</think>", "<|begin_of_thought|>", "<reasoning>",
               "<scratchpad>", "[THINK]"]


def atomic_write(path, write):
    """Write a whole file at once: readers see the old version or the new one, never half of one. The temporary
    file gets a fresh, unguessable name made only for this write, in the same folder, and is closed before it
    replaces the real one (Windows needs that). A link planted under a predictable temporary name can't
    redirect the write (Iso R2-2). `write` is given the open file, in binary. The classroom and setup use this too."""
    path = pathlib.Path(path)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix="." + path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            write(f)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def leads_elsewhere(p):
    """A symbolic link, a Windows junction or any other reparse point: something that leads somewhere else."""
    try:
        st = os.lstat(p)
    except OSError:
        return False
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT)


def plain_file(path):
    """A dataset file the engine is about to read, checked (Iso R2-1): a real file, not a link, junction or other
    reparse point, in a folder that isn't one either, really sitting in that folder. Returns the path, or raises
    OSError with a plain explanation. Hard links aren't links in this sense (Jenn's decision): they are the file."""
    path = pathlib.Path(path)
    for p in (path.parent, path):
        if leads_elsewhere(p):
            raise OSError(f"{p} is a link to somewhere else, so it wasn't used.")
    if not path.is_file():
        raise OSError(f"{path} is missing.")
    if path.resolve().parent != path.parent.resolve():
        raise OSError(f"{path} leads outside its folder, so it wasn't used.")
    return path


def sha(b):
    return hashlib.sha256(b).hexdigest()


def die(msg):
    sys.exit(f"STOP: {msg}")


# ------------------------------------------------------------------ model
# Same model as shakespeare-canonical/train.py (reviewed 2026-12-19).
class Block(nn.Module):
    def __init__(self, c):
        super().__init__()
        d = c["n_embd"]
        self.h, self.p = c["n_head"], c["dropout"]
        self.ln1, self.ln2 = nn.LayerNorm(d), nn.LayerNorm(d)
        self.qkv, self.aproj = nn.Linear(d, 3 * d, bias=False), nn.Linear(d, d, bias=False)
        self.fc, self.mproj = nn.Linear(d, 4 * d, bias=False), nn.Linear(4 * d, d, bias=False)
        self.drop = nn.Dropout(self.p)

    def forward(self, x):
        B, T, C = x.shape
        q, k, v = (t.view(B, T, self.h, C // self.h).transpose(1, 2)
                   for t in self.qkv(self.ln1(x)).split(C, dim=2))
        y = F.scaled_dot_product_attention(q, k, v, is_causal=True,
                                           dropout_p=self.p if self.training else 0.0)
        x = x + self.drop(self.aproj(y.transpose(1, 2).reshape(B, T, C)))
        return x + self.drop(self.mproj(F.gelu(self.fc(self.ln2(x)))))


class GPT(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.c = c
        self.tok = nn.Embedding(c["vocab"], c["n_embd"])
        self.pos = nn.Embedding(c["block_size"], c["n_embd"])
        self.drop = nn.Dropout(c["dropout"])
        self.blocks = nn.ModuleList(Block(c) for _ in range(c["n_layer"]))
        self.ln = nn.LayerNorm(c["n_embd"])
        for n, p in self.named_parameters():
            if p.dim() == 2:
                std = 0.02 / math.sqrt(2 * c["n_layer"]) if "proj" in n else 0.02
                nn.init.normal_(p, 0.0, std)

    def forward(self, idx):
        x = self.drop(self.tok(idx) + self.pos(torch.arange(idx.shape[1], device=idx.device)))
        for b in self.blocks:
            x = b(x)
        return self.ln(x) @ self.tok.weight.T          # input and output share one matrix


def autocast(device):
    return torch.autocast("cuda", dtype=torch.bfloat16, enabled=(device == "cuda"))


# ------------------------------------------------------------------- prep
def read_docs(path):
    path = pathlib.Path(path)
    if path.suffix == ".parquet":
        import pyarrow.parquet as pq
        return pq.read_table(path, columns=["text"])["text"].to_pylist()
    if path.suffix == ".jsonl":
        with open(path, encoding="utf-8") as f:
            return [json.loads(l)["text"] for l in f if l.strip()]
    text = path.read_text(encoding="utf-8")
    if "<|endoftext|>" in text:
        return text.split("<|endoftext|>")
    return text.split("\n\n")          # plain text: a blank line ends a document


def cmd_prep(a):
    out = DATA / a.name
    if out.exists():
        die(f"{out} already exists. Frozen means frozen: pick a new --name.")
    rng = random.Random(a.split_seed)
    if a.source == "tinystories":
        from huggingface_hub import snapshot_download
        snap = pathlib.Path(snapshot_download(TINYSTORIES_REPO, repo_type="dataset", revision=TINYSTORIES_REV,
                                              allow_patterns=["data/*.parquet"], cache_dir=HF_CACHE)) / "data"
        train = [d for f in sorted(snap.glob("train-*.parquet")) for d in read_docs(f)]
        held = [d for f in sorted(snap.glob("validation-*.parquet")) for d in read_docs(f)]
        source = f"TinyStories, snapshot {snap.parent.name}; dev/test from official validation"
    elif a.source.startswith("hf:"):
        # hf:OWNER/REPO/FILE, a file from a Hugging Face dataset (2026-12-24). Saved in the same cache as
        # TinyStories, and the manifest records the exact revision, so anyone can fetch the same bytes.
        from huggingface_hub import hf_hub_download
        spec, _, rev = a.source[3:].partition("@")          # hf:OWNER/REPO/FILE@REVISION pins the exact version
        owner, repo, file = spec.split("/", 2)
        path = pathlib.Path(hf_hub_download(f"{owner}/{repo}", file, repo_type="dataset", revision=rev or None, cache_dir=HF_CACHE))
        train, held = read_docs(path), None
        source = f"Hugging Face {owner}/{repo}, file {file}, revision {path.parent.name}" + (f"; {a.credit}" if a.credit else "")
    else:
        train, held = read_docs(a.source), None
        source = str(a.source)

    def tidy(docs):                    # drop blanks and exact duplicates, keep order
        return list(dict.fromkeys(d.strip() for d in docs if d and d.strip()))
    train = tidy(train)
    rng.shuffle(train)
    if held is None:
        need = a.dev + a.test
        if len(train) < need * 2:
            die(f"only {len(train)} documents; too few for {a.dev} dev + {a.test} test")
        held, train = train[:need], train[need:]
    else:
        held = tidy(held)
        rng.shuffle(held)
    if len(held) < a.dev + a.test:
        die(f"only {len(held)} held-out documents")
    dev, test = held[:a.dev], held[a.dev:a.dev + a.test]
    sealed = set(dev) | set(test)
    before = len(train)
    train = [d for d in train if d not in sealed]
    leaked = before - len(train)
    if a.docs:
        train = train[:a.docs]

    bad = [(m, sum(m in d for d in train + dev + test)) for m in TRACE_MARKS]
    bad = [(m, n) for m, n in bad if n]
    if bad:
        die(f"reasoning-trace markers found: {bad}. Nothing was written.")

    from tokenizers import Tokenizer, models, pre_tokenizers, decoders, trainers
    if a.tokenizer_from:
        src = DATA / a.tokenizer_from / "tokenizer.json"
        tok, tok_note = Tokenizer.from_file(str(src)), f"shared from {a.tokenizer_from}"
    else:
        tok = Tokenizer(models.BPE())
        tok.pre_tokenizer = pre_tokenizers.ByteLevel(add_prefix_space=False)
        tok.decoder = decoders.ByteLevel()
        # trained on TRAIN only, so nothing about dev/test leaks in
        tok.train_from_iterator(train, trainers.BpeTrainer(
            vocab_size=a.vocab, special_tokens=[END], show_progress=False,
            initial_alphabet=pre_tokenizers.ByteLevel.alphabet()))
        tok_note = "trained on this train split"
    if tok.token_to_id(END) != 0:
        die("tokenizer's end marker is not id 0")

    # Iso #14 (2026-12-24): build in a hidden folder and move it into place in one step at the end,
    # so an interrupted build never leaves a half-made dataset under the real name.
    final, out = out, DATA / f".building-{a.name}"
    if out.exists():
        shutil.rmtree(out)                 # left behind by a build that was interrupted
    out.mkdir(parents=True)
    man = dict(name=a.name, version=VERSION, source=source, split_seed=a.split_seed,
               vocab=tok.get_vocab_size(), tokenizer=tok_note,
               train_docs_removed_as_leaks=leaked, splits={})
    for name, docs in (("train", train), ("dev", dev), ("test", test)):
        ids = [0]
        for i in range(0, len(docs), 5000):
            for e in tok.encode_batch(docs[i:i + 5000]):
                ids.extend(e.ids)
                ids.append(0)
        arr = np.array(ids, dtype=np.uint16)
        np.save(out / f"{name}.npy", arr)
        text = "\n\n".join(docs)
        (out / f"{name}.txt").write_bytes(text.encode("utf-8"))
        man["splits"][name] = dict(docs=len(docs), tokens=len(arr),
                                   chars=sum(map(len, docs)), sha256=sha(arr.tobytes()))
    tok.save(str(out / "tokenizer.json"))
    man["tokenizer_sha256"] = sha((out / "tokenizer.json").read_bytes())
    (out / "manifest.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
    os.replace(out, final)
    print(json.dumps(man, indent=2))


def load_split(name, split, device):
    try:                                       # only real files in the dataset's own folder (Iso R2-1)
        man = json.loads(plain_file(DATA / name / "manifest.json").read_text(encoding="utf-8"))
        arr = np.load(plain_file(DATA / name / f"{split}.npy"), allow_pickle=False)
    except OSError as e:
        die(f"{name}/{split} can't be used: {e}")
    if sha(arr.tobytes()) != man["splits"][split]["sha256"]:
        die(f"{name}/{split} no longer matches its manifest. Someone thawed it.")
    return torch.from_numpy(arr.astype(np.int64)).to(device), man


def load_tok(name):
    from tokenizers import Tokenizer
    return Tokenizer.from_file(str(plain_file(DATA / name / "tokenizer.json")))   # never through a link (Iso R2-1)


# ------------------------------------------------------------- measuring
@torch.no_grad()
def grade(model, data, chars, device):
    """Read the whole split once, in fixed windows. No randomness at all, so the
    same weights always get the same grade. Returns (loss per token, bits per char)."""
    was = model.training
    model.eval()
    T = model.c["block_size"]
    n = len(data) - 1
    pad = (-n) % T
    x = F.pad(data[:-1], (0, pad), value=0).view(-1, T)
    y = F.pad(data[1:], (0, pad), value=-100).view(-1, T)
    total = 0.0
    for i in range(0, len(x), 64):
        with autocast(device):
            logits = model(x[i:i + 64])
        total += F.cross_entropy(logits.float().flatten(0, 1), y[i:i + 64].flatten(),
                                 ignore_index=-100, reduction="sum").item()
    model.train(was)
    return total / n, total / math.log(2) / chars


@torch.no_grad()
def write_text(model, tok, prompt, device, seed=7, n=120, temp=0.8):
    was = model.training
    model.eval()
    g = torch.Generator(device=device).manual_seed(seed)      # own dice: never disturbs training
    ids = [0] + tok.encode(prompt).ids
    start = len(ids)
    for _ in range(n):
        x = torch.tensor([ids[-model.c["block_size"]:]], device=device)
        p = F.softmax(model(x)[0, -1].float() / temp, dim=-1)
        t = torch.multinomial(p, 1, generator=g).item()
        if t == 0:
            break
        ids.append(t)
    model.train(was)
    return tok.decode(ids[1:start]), tok.decode(ids[start:])


WORD = re.compile(r"(?:[^\W_]|')+")       # a word: letters, digits and apostrophes


def copy_corpus(text):
    """The training text as words only, ready for longest_copy (Iso V5, 2026-12-24, Jenn approved).
    A word is letters, digits and apostrophes. Capitals count ("Once" isn't "once"); punctuation and spacing
    don't ("dog." is the word dog). A blank line ends one stretch of text, and no match may cross it."""
    parts = re.split(r"\n[^\S\n]*\n", text)
    return " " + " \x00 ".join(" ".join(WORD.findall(p)) for p in parts) + " "


def longest_copy(prompt, new, corpus):
    """Longest run of whole words, touching the generated part, that appears word for word in the training
    text (corpus = copy_corpus(train text)). Long run = reciting. Short run = composing, or just a common
    phrase. Returns (how many words, that stretch exactly as the model wrote it, where it starts)."""
    text = prompt + new
    spans = [m.span() for m in WORD.finditer(text)]
    words = [text[s:e] for s, e in spans]
    first_new = next((k for k, (s, e) in enumerate(spans) if e > len(prompt)), len(words))   # first word that's at least partly new
    best = (0, "", -1)
    for i in range(len(words)):
        j = max(i + best[0] + 1, first_new + 1)
        while j <= len(words) and f" {' '.join(words[i:j])} " in corpus:
            best = (j - i, text[spans[i][0]:spans[j - 1][1]], spans[i][0])
            j += 1
    return best


# --------------------------------------------------------------- training
def lr_at(i, r):
    if i < r["warmup"]:
        return r["lr"] * (i + 1) / r["warmup"]
    f = (i - r["warmup"]) / max(1, r["steps"] - r["warmup"])
    return r["min_lr"] + 0.5 * (1 + math.cos(math.pi * min(1.0, f))) * (r["lr"] - r["min_lr"])


def train_one(a, seed, r):
    device = a.device
    train, man = load_split(a.data, "train", device)
    dev, _ = load_split(a.data, "dev", device)
    dev_chars = man["splits"]["dev"]["chars"]
    tok = load_tok(a.data)
    c = dict(PRESETS[a.size], vocab=man["vocab"], block_size=r["block_size"], dropout=r["dropout"])
    torch.manual_seed(seed)
    model = GPT(c).to(device)
    if a.init_from:                    # fork: start from someone else's weights
        ck = torch.load(a.init_from, map_location=device, weights_only=True)
        if ck["tokenizer_sha256"] != man["tokenizer_sha256"]:
            die("that checkpoint uses a different tokenizer; its token ids mean different things")
        model.load_state_dict(ck["model"])
    n_params = sum(p.numel() for p in model.parameters())
    opt = torch.optim.AdamW(
        [{"params": [p for p in model.parameters() if p.dim() >= 2], "weight_decay": r["weight_decay"]},
         {"params": [p for p in model.parameters() if p.dim() < 2], "weight_decay": 0.0}],
        lr=r["lr"], betas=(r["beta1"], r["beta2"]))
    dice = torch.Generator().manual_seed(seed)                # picks training windows, nothing else

    run = a.run_name or time.strftime(f"{a.data}-{a.size}-{a.tag}-s{seed}-%Y%m%d-%H%M%S")
    folder = RUNS / run
    log = RunLogger(folder)
    changed = {k: v for k, v in r.items() if v != RECIPE[k]}
    info = dict(run=run, version=VERSION, code_sha256=sha(pathlib.Path(__file__).read_bytes()),
                data=a.data, data_sha256=man["splits"]["train"]["sha256"],
                tokenizer_sha256=man["tokenizer_sha256"], size=a.size, n_params=n_params,
                seed=seed, tag=a.tag, model=c, recipe=r, changed_from_recipe=changed,
                init_from=a.init_from, device=device, torch=torch.__version__,
                gpu=torch.cuda.get_device_name() if device == "cuda" else None)
    (folder / "manifest.json").write_text(json.dumps(info, indent=2), encoding="utf-8")
    log.meta(model=dict(n_params=n_params, n_layers=c["n_layer"], d_model=c["n_embd"],
                        n_heads=c["n_head"], ctx_len=c["block_size"], vocab_size=c["vocab"]),
             data=dict(dataset=a.data, train_tokens=len(train)),
             hparams=dict(r, seed=seed, optimizer="AdamW"), max_steps=r["steps"],
             notes=f"tinybench {VERSION}. " + (f"CHANGED: {changed}" if changed else "Baseline recipe."))
    print(f"\n== {run}: {n_params:,} parameters. A clueless model scores "
          f"{math.log(c['vocab']):.2f} = ln({c['vocab']}).", flush=True)

    def save(name, step, bpc):               # all at once: a crash mid-save can't ruin a good file
        atomic_write(folder / name, lambda f: torch.save(dict(
            model=model.state_dict(), optimizer=opt.state_dict(), cfg=c, step=step,
            dev_bpc=bpc, data=a.data, tokenizer_sha256=man["tokenizer_sha256"]), f))

    # train is graded on a slice the size of dev, dropout off, so the two are comparable
    peek = train[:len(dev)]
    peek_chars = len(tok.decode(peek.tolist(), skip_special_tokens=True))
    T, B = r["block_size"], r["batch_size"]
    span = torch.arange(T, device=device)
    best, t0, paused, status = (float("inf"), 0), time.time(), 0.0, "crashed"
    try:
        for i in range(r["steps"] + 1):
            if i % r["eval_every"] == 0 or i in (25, 50, 100) or i == r["steps"]:   # early looks: most change happens there
                t1 = time.time()
                dl, db = grade(model, dev, dev_chars, device)
                tl, tb = grade(model, peek, peek_chars, device)
                log.eval(i, val_loss=dl, train_loss_eval=tl, dev_bpc=db, train_bpc=tb)
                for p in PROMPTS:
                    q, new = write_text(model, tok, p, device)
                    log.sample(i, text=q + new, prompt=p)
                print(f"[{i:>5}] dev {dl:.4f} ({db:.4f} bpc) | train {tl:.4f}", flush=True)
                if db < best[0]:
                    best = (db, i)
                    save("best.pt", i, db)
                paused += time.time() - t1
                if i == r["steps"]:
                    break
            lr = lr_at(i, r)
            for g in opt.param_groups:
                g["lr"] = lr
            at = torch.randint(len(train) - T, (B, 1), generator=dice).to(device)
            x, y = train[at + span], train[at + span + 1]
            with autocast(device):
                logits = model(x)
            loss = F.cross_entropy(logits.float().flatten(0, 1), y.flatten())
            opt.zero_grad(set_to_none=True)
            loss.backward()
            gn = torch.nn.utils.clip_grad_norm_(model.parameters(), r["grad_clip"])
            opt.step()
            if i % 10 == 0:
                if not math.isfinite(loss.item()):
                    log.note(i, "loss stopped being a number")
                    die(f"loss became {loss.item()} at step {i}")
                log.step(i, loss=loss.item(), lr=lr, grad_norm=gn.item(), tokens_seen=(i + 1) * B * T)
        secs = time.time() - t0 - paused
        save("final.pt", r["steps"], db)
        corpus = copy_corpus(plain_file(DATA / a.data / "train.txt").read_text(encoding="utf-8"))
        copies, quotes = [], []
        for p in PROMPTS:
            q, new = write_text(model, tok, p, device)
            n, words, at = longest_copy(q, new, corpus)
            copies.append(n)
            quotes.append(dict(prompt=p, text=q + new, run=n, words=words, start=at))
            print(f"\n> {q}{new}\n  (longest word-for-word match with the training text: {n} words: \"{words}\")")
        row = dict(run=run, data=a.data, size=a.size, params=n_params, tag=a.tag, seed=seed,
                   steps=r["steps"], final_dev_loss=round(dl, 5), final_dev_bpc=round(db, 5),
                   best_dev_bpc=round(best[0], 5), best_step=best[1], final_train_bpc=round(tb, 5),
                   longest_copy=max(copies), train_seconds=round(secs, 1),
                   changed=json.dumps(changed), init_from=a.init_from or "")
        append(RESULTS, row)
        summary = json.dumps(dict(row, quotes=quotes), indent=2).encode("utf-8")
        atomic_write(folder / "summary.json", lambda f: f.write(summary))   # whole file at once: never half a summary (Iso V7)
        status = "finished"
        print(f"\nDONE seed {seed}: final {db:.4f} bpc, best {best[0]:.4f} at step {best[1]}, "
              f"{secs:.0f}s of training", flush=True)
    finally:
        log.finish(status)
        log.close()


def append(path, row):
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row))
        if new:
            w.writeheader()
        w.writerow(row)


def cmd_train(a):
    r = dict(RECIPE)
    for kv in a.set or []:
        k, _, v = kv.partition("=")
        if k not in r:
            die(f"unknown setting {k}. Choose from {list(r)}")
        r[k] = type(RECIPE[k])(v)
    if a.tag == "baseline" and (r != RECIPE or a.init_from):
        die("this changes the baseline recipe, so give it a name with --tag")
    if a.device == "cuda" and not torch.cuda.is_available():
        die("no GPU found; use --device cpu")
    torch.use_deterministic_algorithms(True)
    if a.run_name and len(a.seeds) > 1:
        die("--run-name works with one seed")
    for s in a.seeds:
        train_one(a, s, r)


# --------------------------------------------------------------- the rest
def cmd_compare(a):
    if not RESULTS.exists():
        die("no results yet")
    groups = {}
    for row in csv.DictReader(open(RESULTS, encoding="utf-8")):
        if a.data and row["data"] != a.data:
            continue
        key = (row["data"], row["size"], row["tag"], row["steps"], row["changed"], row["init_from"])
        groups.setdefault(key, {})[row["seed"]] = row          # a rerun of a seed replaces it
    print(f"{'data':<16}{'size':<7}{'tag':<16}{'steps':>6}{'seeds':>6}  {'final dev bpc':<20}{'copy':>5}")
    for key, rows in sorted(groups.items()):
        v = [float(x["final_dev_bpc"]) for x in rows.values()]
        sd = f"+/- {np.std(v, ddof=1):.4f}" if len(v) > 1 else "(one seed)"
        cp = max(int(x["longest_copy"]) for x in rows.values())
        print(f"{key[0]:<16}{key[1]:<7}{key[2]:<16}{key[3]:>6}{len(v):>6}  {np.mean(v):.4f} {sd:<12}{cp:>5}")
    print("\nOnly compare rows with the same data. A gap no bigger than the +/- may just be luck.")


def load_ckpt(path, device):
    ck = torch.load(path, map_location=device, weights_only=True)
    m = GPT(ck["cfg"]).to(device)
    m.load_state_dict(ck["model"])
    return m.eval(), ck


def cmd_sample(a):
    m, ck = load_ckpt(a.ckpt, a.device)
    q, new = write_text(m, load_tok(ck["data"]), a.prompt, a.device, a.seed, a.n, a.temp)
    print(q + new)


def cmd_test(a):
    m, ck = load_ckpt(a.ckpt, a.device)
    name = a.data or ck["data"]
    test, man = load_split(name, "test", a.device)
    if man["tokenizer_sha256"] != ck["tokenizer_sha256"]:
        die("this checkpoint and that dataset use different tokenizers")
    loss, bpc = grade(m, test, man["splits"]["test"]["chars"], a.device)
    append(TESTLOG, dict(when=time.strftime("%Y-%m-%d %H:%M:%S"), data=name, ckpt=a.ckpt,
                         loss=round(loss, 5), bpc=round(bpc, 5)))
    n = sum(row["data"] == name for row in csv.DictReader(open(TESTLOG, encoding="utf-8")))
    print(f"TEST {name}: loss {loss:.4f}, {bpc:.4f} bpc. This test set has now been opened {n} time(s).")


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")   # newborns babble; Windows panics
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prep"); p.set_defaults(f=cmd_prep)
    p.add_argument("--name", required=True)
    p.add_argument("--source", default="tinystories", help="tinystories, hf:OWNER/REPO/FILE[@REVISION], or a .txt/.jsonl/.parquet file")
    p.add_argument("--credit", default="", help="who made the data, and its license, for the manifest")
    p.add_argument("--docs", type=int, default=None, help="limit on training documents")
    p.add_argument("--dev", type=int, default=1000)
    p.add_argument("--test", type=int, default=1000)
    p.add_argument("--vocab", type=int, default=2048)
    p.add_argument("--tokenizer-from", help="reuse another dataset's tokenizer")
    p.add_argument("--split-seed", type=int, default=1234)
    p = sub.add_parser("train"); p.set_defaults(f=cmd_train)
    p.add_argument("--data", required=True)
    p.add_argument("--size", choices=PRESETS, default="1m")
    p.add_argument("--seeds", type=int, nargs="+", default=[1, 2, 3])
    p.add_argument("--tag", default="baseline")
    p.add_argument("--set", nargs="+", metavar="KEY=VALUE", help="change part of the recipe")
    p.add_argument("--init-from", help="fork from a checkpoint")
    p.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    p.add_argument("--run-name", help="use this folder name (one seed only)")
    p = sub.add_parser("compare"); p.set_defaults(f=cmd_compare)
    p.add_argument("--data")
    p = sub.add_parser("sample"); p.set_defaults(f=cmd_sample)
    p.add_argument("ckpt"); p.add_argument("prompt")
    p.add_argument("--seed", type=int, default=7)
    p.add_argument("--n", type=int, default=200)
    p.add_argument("--temp", type=float, default=0.8)
    p.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    p = sub.add_parser("test"); p.set_defaults(f=cmd_test)
    p.add_argument("ckpt"); p.add_argument("--data")
    p.add_argument("--device", choices=["cuda", "cpu"], default="cuda")
    a = ap.parse_args()
    a.f(a)


if __name__ == "__main__":
    main()
