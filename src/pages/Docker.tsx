import { CopyButton, Reveal } from 'fancy-ui-react'
import { WheatPenny } from '../components/WheatPenny'
import { useVoice } from '../lib/speak'

const CHEATSHEET = `# 1. build the clean image on the Docker host (jack)
docker build -t hweat-recalc .

# 2. stage the evidence there (the readers are vendored in this repo)
rsync -a --exclude=node_modules --exclude=dist ./ jack:/tmp/hweat-recalc/site/
rsync -a ~/projects/kb/projects/scripts/brine/ jack:/tmp/hweat-recalc/kb/projects/scripts/brine/
rsync -a ~/Library/Logs/kb-mirror.jsonl ~/Library/Logs/kb-rebuild-le-sites.jsonl ~/Library/Logs/kb-prices.jsonl jack:/tmp/hweat-recalc/logs/
sqlite3 ~/.local/share/opencode/opencode.db ".backup '/tmp/opencode-snapshot.db'"
rsync -a /tmp/opencode-snapshot.db jack:/tmp/hweat-recalc/opencode/opencode.db

# 3. run: the evidence read-only, the site writable
ssh jack 'docker run --rm \
  -v /tmp/hweat-recalc/site:/lab/site \
  -v /tmp/hweat-recalc/kb:/lab/kb:ro \
  -v /tmp/hweat-recalc/logs:/lab/logs:ro \
  -v /tmp/hweat-recalc/opencode:/lab/opencode \
  hweat-recalc'

# 4. copy the four derived files back, then rebuild
rsync -a jack:/tmp/hweat-recalc/site/src/data/{usage,rebuild,ledger,cost}.json src/data/
npm run build

# live vault instead of vendor/lab:
# rsync -a ~/projects/kb/scripts/lab/ jack:/tmp/hweat-recalc/kb/scripts/lab/
# add -e LAB_DIR=/lab/kb/scripts/lab to the docker run line`

const NOTES = [
  {
    title: 'where the readers live',
    body: 'The lab readers are not in this repo. vendor/lab/ carries the five the recalc needs, with hashes in vendor/lab/README.md; the source of truth is ~/projects/kb/scripts/lab/. Set LAB_DIR to use the live vault.',
  },
  {
    title: 'why a container',
    body: 'The host has node_modules, a Homebrew python and a shell history. The recalc must not depend on any of them, so the image is pinned to node 24 + python 3 and the evidence is mounted, never installed.',
  },
  {
    title: 'why the database is writable',
    body: 'SQLite opens a journal beside the file even for a read. The snapshot is staged on the Docker host and mounted read-write; it is disposable, and the live opencode.db is never touched.',
  },
  {
    title: 'why $HOME is linked',
    body: 'Some lab readers still default to Path.home(). The container links ~/.local/share/opencode/opencode.db and ~/Library/Logs to the mounts, so no host home directory is needed.',
  },
  {
    title: 'what it re-derives',
    body: 'usage.json, rebuild.json, ledger.json and cost.json. The Isotope page reads the last two; the Pitch page reads the first two. No number is invented in the container.',
  },
]

export function Docker() {
  const { say } = useVoice()

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-50 border-b border-line bg-ink/80 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-5 py-3 sm:px-8">
          <a href="#/" className="flex items-center gap-3">
            <WheatPenny size={28} />
            <span className="font-semibold tracking-tight text-cream">{say('Hwheat Penny')}</span>
            <code className="hidden font-mono text-xs text-muted/60 sm:inline">docker</code>
          </a>
          <a
            href="#/"
            className="rounded-full border border-line bg-surface px-3 py-1.5 text-xs tracking-wide text-muted transition-colors hover:text-cream"
          >
            {say('back home')}
          </a>
        </div>
      </header>

      <section className="relative overflow-hidden border-b border-line/70">
        <div className="plot-grid pointer-events-none absolute inset-0" aria-hidden="true" />
        <div className="relative mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-20">
          <Reveal preset="fade-up">
            <p className="inline-flex items-center gap-2 rounded-full border border-line bg-surface/80 px-3 py-1 text-xs tracking-wide text-muted">
              <span className="h-1.5 w-1.5 rounded-full bg-copper" />
              {say('docker · a clean recalc')}
            </p>
          </Reveal>
          <Reveal preset="fade-up" delay={60}>
            <h1 className="mt-6 max-w-3xl text-4xl leading-[1.05] font-semibold tracking-tight text-cream sm:text-6xl">
              {say('The clean container')}
            </h1>
          </Reveal>
          <Reveal preset="fade-up" delay={120}>
            <p className="mt-5 max-w-2xl text-lg leading-8 text-muted">
              {say(
                'Every number on this site is derived from the lab, and the lab is a moving machine. This is the cheatsheet that re-derives them in a pinned container: no host node_modules, no host python, the evidence mounted read-only.',
              )}
            </p>
          </Reveal>
          <Reveal preset="fade-up" delay={180}>
            <div className="mt-6 flex flex-wrap items-center gap-3">
              <CopyButton value={CHEATSHEET} label="Copy the cheatsheet" copiedLabel="Copied" size="sm" />
              <a
                href="#/isotopes/cornichon"
                className="rounded-full border border-line bg-surface px-3 py-1.5 text-xs tracking-wide text-muted transition-colors hover:text-cream"
              >
                {say('the live numbers')} →
              </a>
            </div>
          </Reveal>
        </div>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-20">
        <Reveal preset="fade-up">
          <p className="text-xs tracking-[0.16em] text-copper uppercase">{say('the cheatsheet')}</p>
          <h2 className="mt-3 text-2xl font-semibold tracking-tight text-cream">
            {say('Build, stage, run, copy back')}
          </h2>
        </Reveal>
        <div className="relative mt-6 overflow-hidden rounded-2xl border border-line bg-[#0c0a0c] p-5 sm:p-7">
          <div className="flex items-center justify-between gap-3">
            <p className="text-xs tracking-[0.16em] text-muted uppercase">{say('host: jack')}</p>
            <CopyButton value={CHEATSHEET} label="Copy" copiedLabel="Copied" size="sm" />
          </div>
          <pre className="mt-4 overflow-x-auto font-mono text-[13px] leading-6 text-cream/90">
            <code>{CHEATSHEET}</code>
          </pre>
        </div>

        <div className="mt-8 grid gap-4 sm:grid-cols-2">
          {NOTES.map((note) => (
            <div key={note.title} className="rounded-2xl border border-line bg-surface p-5">
              <p className="text-xs tracking-[0.16em] text-wheat uppercase">{say(note.title)}</p>
              <p className="mt-2 text-sm leading-6 text-muted">{say(note.body)}</p>
            </div>
          ))}
        </div>

        <p className="mt-8 max-w-2xl text-sm leading-6 text-muted/80">
          {say(
            'If the mirror is refusing to start, the recalc still runs: ledger.json is read from the append-only log, not from /status. The Isotope page says which source it used.',
          )}
        </p>
      </section>

      <footer className="border-t border-line/70">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between px-5 py-8 sm:px-8">
          <a href="#/" className="text-sm text-muted hover:text-cream">
            ← {say('home')}
          </a>
          <span className="font-mono text-xs text-muted/60">hweat-penny · docker</span>
        </div>
      </footer>
    </div>
  )
}
