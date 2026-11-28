import { BorderBeam, Reveal } from 'fancy-ui-react'
import { WheatPenny } from '../components/WheatPenny'
import rebuild from '../data/rebuild.json'
import usage from '../data/usage.json'
import { useVoice } from '../lib/speak'

const FACTS = [
  {
    label: 'spec isotopes created',
    value: String(usage.creation.spec),
    note: `plus ${usage.creation.intent} intent isotopes`,
  },
  {
    label: 'created on one day',
    value: String(usage.creation.bulkCount),
    note: usage.creation.bulkDay ?? 'no bulk day',
  },
  {
    label: 'spend on creation buckets',
    value: `${(usage.creation.pricedShare * 100).toFixed(1)}%`,
    note: `$${usage.creation.pricedSpendUsd.toFixed(4)} of $${usage.creation.totalSpendUsd.toFixed(2)} / ${usage.creation.messages.toLocaleString()} messages`,
  },
  {
    label: 'tools ever called',
    value: `${usage.adoption.used}/${usage.adoption.exposed}`,
    note: `${usage.adoption.unused} exposed tools never called`,
  },
]

const REGISTER = [
  {
    risk: 'CVE-2026-123633 on bookworm',
    alt: 'HTTP/2 off',
    need: 'h2 multiplexing / performance',
    owner: 'edge owner / when a fixed package lands',
  },
  {
    risk: 'CVE-2026-123633 on bookworm',
    alt: 'source build 1.30.7',
    need: 'distro package management / unattended-upgrades provenance',
    owner: 'edge owner / when bookworm ships a fixed package',
  },
  {
    risk: 'CVE-2026-123633 on bookworm',
    alt: 'move to trixie',
    need: 'stability / ops churn',
    owner: 'platform owner / migration window',
  },
  {
    risk: 'lab.jamesgibson.co stale A record',
    alt: 'update or retire the record',
    need: 'the lab’s public reachability',
    owner: 'DNS owner / next WAN-IP change',
  },
]

const FIRST_MONTH = usage.precision.months[0]
const LAST_MONTH = usage.precision.months[usage.precision.months.length - 1]

const NAMED_SHARE = usage.motives.motives
  .filter((motive) => motive.key !== 'other')
  .reduce((sum, motive) => sum + motive.share, 0)

const ALTERNATIVES = [
  { name: 'HTTP/2 off', price: 'one rotation to verify cve_safe; reverted on the fixed build', cost: 'the h2 need', state: 'taken' },
  { name: 'Source build 1.30.7', price: 'the build’s rotations', cost: 'package provenance', state: 'taken' },
  { name: 'Move to trixie', price: 'the migration’s rotations', cost: 'the stability need', state: 'open' },
  { name: 'Accept', price: 'the monitoring rotations', cost: 'the residual risk', state: 'open' },
]

export function Pitch() {
  const { say } = useVoice()

  return (
    <div className="min-h-screen">
      <header className="sticky top-0 z-50 border-b border-line bg-ink/80 backdrop-blur">
        <div className="mx-auto flex w-full max-w-6xl items-center justify-between gap-4 px-5 py-3 sm:px-8">
          <a href="#/" className="flex items-center gap-3">
            <WheatPenny size={28} />
            <span className="font-semibold tracking-tight text-cream">{say('Hwheat Penny')}</span>
            <code className="hidden font-mono text-xs text-muted/60 sm:inline">pitch</code>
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
              {say('pitch · the trade-off')}
            </p>
          </Reveal>
          <Reveal preset="fade-up" delay={60}>
            <h1 className="mt-6 max-w-3xl text-4xl leading-[1.05] font-semibold tracking-tight text-cream sm:text-6xl">
              {say('A security trade-off is not a flag')}
            </h1>
          </Reveal>
          <Reveal preset="fade-up" delay={120}>
            <p className="mt-5 max-w-2xl text-lg leading-8 text-muted">
              {say(
                'It is a price in pennies and a cost in the business need the alternative removes.',
              )}
            </p>
          </Reveal>
        </div>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
        <Reveal preset="fade-up">
          <h2 className="text-2xl font-semibold tracking-tight text-cream">{say('The register')}</h2>
          <p className="mt-2 max-w-2xl text-muted">
            {say(
              'Four fields, not one. An “accepted” entry without the alternative and the counter-need is an unowned risk.',
            )}
          </p>
        </Reveal>

        <div className="mt-8 overflow-hidden rounded-2xl border border-line bg-surface">
          <p className="border-b border-line px-6 py-3 text-xs tracking-[0.16em] text-copper uppercase">
            {say('risk → alternative → need → owner')}
          </p>
          <div className="overflow-x-auto">
            <table className="w-full min-w-[720px] text-sm">
              <thead>
                <tr className="border-b border-line text-left text-xs tracking-[0.12em] text-muted uppercase">
                  <th className="px-6 py-3 font-medium">{say('risk')}</th>
                  <th className="px-6 py-3 font-medium">{say('alternative')}</th>
                  <th className="px-6 py-3 font-medium">{say('business need it counters')}</th>
                  <th className="px-6 py-3 font-medium">{say('owner / revisit')}</th>
                </tr>
              </thead>
              <tbody>
                {REGISTER.map((row) => (
                  <tr key={`${row.risk}-${row.alt}`} className="border-t border-line first:border-t-0">
                    <td className="px-6 py-4 text-cream">{row.risk}</td>
                    <td className="px-6 py-4 text-muted">{row.alt}</td>
                    <td className="px-6 py-4 text-muted">{row.need}</td>
                    <td className="px-6 py-4 text-muted">{row.owner}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="border-y border-line/70 bg-surface/30">
        <div className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
          <Reveal preset="fade-up">
            <h2 className="text-2xl font-semibold tracking-tight text-cream">{say('Two currencies')}</h2>
          </Reveal>
          <div className="mt-8 grid gap-6 lg:grid-cols-2">
            <div className="relative overflow-hidden rounded-2xl border border-line bg-surface p-6">
              <BorderBeam colorFrom="#d99a55" colorTo="#e7c891" duration={9} size={180} glow={0.4} />
              <p className="text-xs tracking-[0.16em] text-copper uppercase">{say('pennies to verify')}</p>
              <p className="mt-3 text-muted">
                {say(
                  'The alternative is a proof: one rotation per verified subject. HTTP/2 off is one posture rotation for cve_safe; a migration is every vhost, route and service re-verified.',
                )}
              </p>
            </div>
            <div className="rounded-2xl border border-line bg-surface p-6">
              <p className="text-xs tracking-[0.16em] text-wheat uppercase">{say('a need to adopt')}</p>
              <p className="mt-3 text-muted">
                {say(
                  'The same alternative costs a named business need — h2 performance, stability, public reachability. The critic quotes both; it does not collapse the proof into the need.',
                )}
              </p>
            </div>
          </div>
        </div>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
        <Reveal preset="fade-up">
          <h2 className="text-2xl font-semibold tracking-tight text-cream">{say('The work is done either way')}</h2>
          <p className="mt-2 max-w-2xl text-muted">
            {say(
              'This is not a proposal to do new work. A team that publishes studies rebuilds on a cadence; the next agent meets the same upgrade whether or not anyone accepts an argument. The question is what the repeat costs: time, tokens, money, risk.',
            )}
          </p>
          <p className="mt-4 max-w-2xl text-muted">
            {say(
              'The first pass buys the derivation. Every later pass buys the replay. That is the offer: the same work, priced at the repeat.',
            )}
          </p>
          <p className="mt-4 max-w-2xl text-muted">
            {say(
              'The proof of breadth is the seed family: the 42i lab needed documentation, and the same rules now carry a research dashboard, a railhead context and a security pitch. Different subjects, different depths, one guard. The concept contorts; the rules do not.',
            )}
          </p>
        </Reveal>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
        <Reveal preset="fade-up">
          <h2 className="text-2xl font-semibold tracking-tight text-cream">{say('The witness')}</h2>
          <p className="mt-2 max-w-2xl text-muted">
            {say(
              'The posture loop is a witness: local, deterministic, no model spend. cert_collect plus cert_posture is one loop; each step is an isotope, each vhost a rotation. A passing loop is sterile only because its unit was never named; pickled, a pass is one witnessed rotation of a declared penny.',
            )}
          </p>
        </Reveal>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
        <Reveal preset="fade-up">
          <h2 className="text-2xl font-semibold tracking-tight text-cream">{say('Audit assurance')}</h2>
          <p className="mt-2 max-w-2xl text-muted">
            {say(
              'A pickle is not a shortcut around the audit. It is the audit. A rebuild without a record may have happened, and nobody can show it. The pickled scenario gives the rebuild a declared id, a witnessed rotation, a seal over the pickle and its source, and a contiguous sequence in which a gap is a finding.',
            )}
          </p>
          <p className="mt-4 max-w-2xl text-muted">
            {say(
              'So the saving does not trade assurance for speed. The same artefact that lets the second run replay is the one that lets a reviewer prove the first. That is what doing the work either way costs when it is unaudited: the work is real, and unprovable.',
            )}
          </p>
        </Reveal>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
        <Reveal preset="fade-up">
          <h2 className="text-2xl font-semibold tracking-tight text-cream">{say('The warning that kept coming back')}</h2>
          <p className="mt-2 max-w-2xl text-muted">
            {say(
              'The Node 20 deprecation is the worked example. Several threads saw it in the deploy log and said so; none fixed it, because the warning was an unpickled penny — an observation with no declared unit, no witness and no owner. It was true every time, and every time it changed nothing.',
            )}
          </p>
          <p className="mt-4 max-w-2xl text-muted">
            {say(
              'Pickled, it became one rule and one check: the publish workflow uses the current LTS Node and the action majors that run on it, and the guard refuses a build that pins an older major. Seventeen seeds moved from a warning someone mentioned to a green deploy with no annotations in one pass, and the family cannot regress without failing its own build.',
            )}
          </p>
          <p className="mt-4 max-w-2xl text-cream">
            {say(
              'The warning was information; the rule is a penny — declared, witnessed by the guard, and paid once. That is what authorizes the agent that never asked to make the upgrade: the rule and the guard are the review, so an update that passes can be made without a per-change permission.',
            )}
          </p>
        </Reveal>
      </section>

      <section className="border-y border-line/70 bg-surface/30" id="receipts">
        <div className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
          <Reveal preset="fade-up">
            <p className="text-xs tracking-[0.16em] text-copper uppercase">{say('the receipts')}</p>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight text-cream">
              {say('A pitch with numbers, not adjectives')}
            </h2>
            <p className="mt-2 max-w-2xl text-muted">
              {say(
                'The ledger says what an isotope creation cost and what the tools actually did. It also says what it does not know.',
              )}
            </p>
          </Reveal>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {FACTS.map((fact) => (
              <div key={fact.label} className="rounded-xl border border-line bg-surface p-5">
                <p className="font-mono text-3xl font-semibold text-cream">{fact.value}</p>
                <p className="mt-1 text-xs tracking-[0.12em] text-muted uppercase">{say(fact.label)}</p>
                <p className="mt-2 text-xs text-muted/70">{say(fact.note)}</p>
              </div>
            ))}
          </div>

          <Reveal preset="fade-up">
            <div className="mt-8 overflow-hidden rounded-2xl border border-line bg-surface">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-line px-6 py-3">
                <p className="text-xs tracking-[0.16em] text-copper uppercase">
                  {say('the marker — two accounts, one rate')}
                </p>
                <code className="text-xs text-muted/70">{say('do not post across the line')}</code>
              </div>
              <div className="grid md:grid-cols-2">
                <div className="p-6">
                  <p className="text-xs tracking-[0.12em] text-muted uppercase">
                    {say('task cost · unit of account')}
                  </p>
                  <p className="mt-2 font-mono text-2xl font-semibold text-cream">
                    1 declared penny = 1 rotation
                  </p>
                  <p className="mt-3 text-sm text-muted">
                    {say(
                      `The cost centre reads ${usage.rotation.isotopes[0]?.pennies.toFixed(1) ?? '…'}p; the profit centre ${usage.rotation.isotopes[1]?.pennies.toFixed(1) ?? '…'}p. That multiple is the argument, and it travels unchanged between planes.`,
                    )}
                  </p>
                </div>
                <div className="relative border-t border-dashed border-copper/60 p-6 md:border-t-0 md:border-l">
                  <span className="absolute -top-3 left-6 bg-surface px-2 font-mono text-xs text-copper">
                    ${usage.rotation.pennyPriceUsd?.toFixed(6) ?? '—'} / penny
                  </span>
                  <p className="text-xs tracking-[0.12em] text-muted uppercase">
                    {say('token cost · unit of payment')}
                  </p>
                  <p className="mt-2 font-mono text-2xl font-semibold text-cream">
                    ${usage.creation.totalSpendUsd.toFixed(2)}
                  </p>
                  <p className="mt-3 text-sm text-muted">
                    {say(
                      `${usage.creation.messages.toLocaleString()} messages in opencode.db. A plane-local input bill — not a price of the work.`,
                    )}
                  </p>
                </div>
              </div>
              <div className="border-t border-line px-6 py-4">
                <code className="text-xs text-muted/70">
                  {`rotation.py: a penny is one rotation, priced here at $${usage.rotation.pennyPriceUsd?.toFixed(6) ?? '—'}`}
                </code>
                <p className="mt-2 text-xs text-muted">
                  {say(
                    'Unpriced is not free, and declared is not witnessed. The rate is a translation, not an expense: quote the isotope in pennies, keep the dollar price of a penny in its own column. A reconciliation difference, not a cost of the task.',
                  )}
                </p>
              </div>
            </div>
          </Reveal>

          <Reveal preset="fade-up">
            <div className="mt-8 rounded-2xl border border-line bg-surface p-6">
              <p className="text-xs tracking-[0.16em] text-copper uppercase">
                {say('does the same task get cheaper?')}
              </p>
              <div className="mt-4 grid gap-6 md:grid-cols-2">
                <div>
                  <p className="text-sm text-cream">{say('Billed dollars per repeated call — no')}</p>
                  <p className="mt-2 font-mono text-2xl font-semibold text-cream">
                    {usage.learning.signatures.medianLateOverEarly?.toFixed(2) ?? '—'}×
                  </p>
                  <p className="mt-2 text-sm text-muted">
                    {say(
                      `${usage.learning.signatures.dropping} cheaper, ${usage.learning.signatures.rising} dearer across ${usage.learning.signatures.eligible} repeated signatures. The token bill does not show a general drop.`,
                    )}
                  </p>
                </div>
                <div>
                  <p className="text-sm text-cream">
                    {say('Pennies per verified answer — one clear case')}
                  </p>
                  <p className="mt-2 font-mono text-2xl font-semibold text-cream">
                    {usage.learning.rotations[0]?.ratio != null
                      ? `${usage.learning.rotations[0].ratio.toFixed(2)}×`
                      : '—'}
                  </p>
                  <p className="mt-2 text-sm text-muted">
                    {say(
                      `${usage.learning.rotations[0]?.isotope ?? 'one intent'} fell from $${usage.learning.rotations[0]?.earlyCostUsd.toFixed(6) ?? '—'} to $${usage.learning.rotations[0]?.lateCostUsd.toFixed(6) ?? '—'} as its rotations doubled. The next intent rose ${usage.learning.rotations[1]?.ratio?.toFixed(2) ?? '—'}×. Three intents is a finding, not a law.`,
                    )}
                  </p>
                </div>
              </div>
              <div className="mt-4 grid gap-4 border-t border-line pt-4 sm:grid-cols-2">
                <div>
                  <p className="text-xs tracking-[0.12em] text-muted uppercase">
                    {say('precision, with the price frozen')}
                  </p>
                  <p className="mt-1 font-mono text-sm text-cream">
                    {((FIRST_MONTH?.editErrorRate ?? 0) * 100).toFixed(2)}% →
                    {((LAST_MONTH?.editErrorRate ?? 0) * 100).toFixed(2)}% failed edits
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    {say(
                      `median $${(LAST_MONTH?.medianEditCostUsd ?? 0).toFixed(6)} per edit, unchanged. Read and grep specificity did not rise — the gain is fewer failed edits.`,
                    )}
                  </p>
                </div>
                <div>
                  <p className="text-xs tracking-[0.12em] text-muted uppercase">
                    {say('the repair tax')}
                  </p>
                  <p className="mt-1 font-mono text-sm text-cream">
                    {(usage.precision.repairs.rate * 100).toFixed(1)}% of failed edits repaired
                  </p>
                  <p className="mt-1 text-xs text-muted">
                    {say(
                      `${usage.precision.repairs.repaired} of ${usage.precision.repairs.errors} failed edits led to a same-file edit inside ten minutes. The retry is a real cost of the task.`,
                    )}
                  </p>
                  <p className="mt-2 text-xs text-muted">
                    {say(
                      `Question calls failed ${usage.precision.questions.errors}/${usage.precision.questions.calls}: ${usage.precision.questions.types['tool.execution'] ?? 0} client-can't-show, ${usage.precision.questions.types['aborted'] ?? 0} dismissed, ${usage.precision.questions.types['tool.input-json'] ?? 0} malformed JSON — re-asked ${usage.precision.questions.malformedJson[0]?.retrySeconds ?? '—'}s later with quotes escaped. Quoted calls were not more fragile in the record.`,
                    )}
                  </p>
                </div>
              </div>
              <p className="mt-4 border-t border-line pt-4 text-xs text-muted">
                {say(
                  'The learning curve is a claim about the unit of account, not the token bill. A shared checklist pays in pennies; dollars stay plane-local.',
                )}
              </p>
            </div>
          </Reveal>

          <Reveal preset="fade-up">
            <div className="mt-8">
              <p className="text-xs tracking-[0.16em] text-copper uppercase">
                {say('the three questions behind the calls')}
              </p>
              <div className="mt-4 grid gap-4 lg:grid-cols-3">
                {usage.motives.motives.filter((motive) => motive.key !== 'other').map((motive) => (
                  <div key={motive.key} className="rounded-2xl border border-line bg-surface p-6">
                    <p className="text-sm text-cream">{say(`“${motive.prompt}”`)}</p>
                    <p className="mt-3 font-mono text-2xl font-semibold text-cream">
                      {motive.calls.toLocaleString()}
                    </p>
                    <p className="mt-1 text-xs text-muted">
                      {say(`${(motive.share * 100).toFixed(1)} percent of all tool calls`)}
                    </p>
                    <code className="mt-3 block truncate text-xs text-muted/70"
                          title={motive.example}>
                      {motive.example}
                    </code>
                  </div>
                ))}
              </div>
              <p className="mt-4 max-w-3xl text-sm text-muted">
                {say(
                  `Together these name ${(NAMED_SHARE * 100).toFixed(1)} percent of ${usage.motives.calls.toLocaleString()} calls. A batch is six or more edits to one file inside five minutes; the longest ran ${usage.motives.batches.longest} deep. The rest are commands whose motive the ledger cannot honestly name.`,
                )}
              </p>
            </div>
          </Reveal>

          <Reveal preset="fade-up">
            <div className="mt-8 overflow-hidden rounded-2xl border border-line bg-surface">
              <p className="border-b border-line px-6 py-3 text-xs tracking-[0.16em] text-copper uppercase">
                {say('what the tools do')}
              </p>
              <div className="overflow-x-auto">
                <table className="w-full min-w-[720px] text-sm">
                  <thead>
                    <tr className="border-b border-line text-left text-xs tracking-[0.12em] text-muted uppercase">
                      <th className="px-6 py-3 font-medium">{say('verb')}</th>
                      <th className="px-6 py-3 text-right font-medium">{say('calls')}</th>
                      <th className="px-6 py-3 text-right font-medium">{say('share')}</th>
                      <th className="px-6 py-3 font-medium">{say('what it looks like')}</th>
                    </tr>
                  </thead>
                  <tbody>
                    {usage.patterns.verbs.slice(0, 6).map((row) => (
                      <tr key={row.verb} className="border-t border-line first:border-t-0">
                        <td className="px-6 py-3 text-cream">{say(row.verb)}</td>
                        <td className="px-6 py-3 text-right font-mono text-cream">
                          {row.calls.toLocaleString()}
                        </td>
                        <td className="px-6 py-3 text-right font-mono text-muted">
                          {(row.share * 100).toFixed(1)}%
                        </td>
                        <td className="px-6 py-3 font-mono text-xs text-muted/80">
                          {row.example}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </Reveal>

          <p className="mt-6 max-w-3xl text-sm text-muted">
            {say(
              `The commonest pair is ${usage.patterns.sequences[0]?.pair ?? 'none'}: a tool chain is a habit, not a single call. ${usage.patterns.modifiers[0]?.calls.toLocaleString() ?? '0'} calls carried ${usage.patterns.modifiers[0]?.name ?? 'context'}. Of ${usage.adoption.exposed} exposed MCP tools, ${usage.adoption.unused} were never called — Synapse stopped at ${usage.adoption.synapseLast ?? 'an unknown date'}, and this ADHD is standalone (${usage.adoption.adhdUsed}/${usage.adoption.adhdTotal}).`,
            )}
          </p>
          <p className="mt-3 max-w-3xl text-xs text-muted/70">
            {say(
              `The ADHD proxy is counted too: ${usage.proxy.wrappers} wrappers unwrapped into ${usage.proxy.proxiedCalls} calls (${usage.proxy.targets.map((row) => `${row.tool} ×${row.calls}`).join(', ') || 'none'}), plus ${usage.proxy.peerAliases.length} peer aliases. Minted tool names change; the ledger follows the JSON-RPC target underneath.`,
            )}
          </p>
          <p className="mt-4 max-w-3xl text-xs text-muted/70">
            {say(`Measured ${usage.measuredAt}. ${usage.source}. ${usage.note}`)}
          </p>
        </div>
      </section>

      <section className="border-y border-line/70 bg-surface/30">
        <div className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
          <Reveal preset="fade-up">
            <h2 className="text-2xl font-semibold tracking-tight text-cream">
              {say('The worked example')}
            </h2>
            <p className="mt-2 max-w-2xl text-muted">
              {say('Bookworm had no fixed nginx. “Upgrade” was not the action; the alternatives were — and the source build skipped the distro channels:')}
            </p>
          </Reveal>

          <div className="mt-8 grid gap-6 sm:grid-cols-2 lg:grid-cols-4">
            {ALTERNATIVES.map((a) => (
              <div key={a.name} className="rounded-2xl border border-line bg-surface p-6">
                <div className="flex items-center justify-between gap-3">
                  <h3 className="font-semibold text-cream">{a.name}</h3>
                  <span className={a.state === 'taken' ? 'text-xs tracking-wider text-copper uppercase' : 'text-xs tracking-wider text-muted uppercase'}>
                    {a.state}
                  </span>
                </div>
                <p className="mt-3 text-sm text-muted">{a.price}</p>
                <p className="mt-2 text-sm text-muted">{a.cost}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="border-y border-line/70 bg-surface/30" id="rebuild">
        <div className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
          <Reveal preset="fade-up">
            <p className="text-xs tracking-[0.16em] text-copper uppercase">{say('the rebuild')}</p>
            <h2 className="mt-3 text-2xl font-semibold tracking-tight text-cream">
              {say('Twelve sites, one operation, one price')}
            </h2>
            <p className="mt-2 max-w-2xl text-muted">
              {say(
                `The Pages rebuild is a set, not a chore. ${rebuild.success} sites rebuilt in ${rebuild.repeat.seconds}s. The first run cost ${rebuild.first.pennies}p because it paid for the restart and the script. The repeat cost ${rebuild.repeat.pennies}p because an agent still had to invoke it and read the result.`,
              )}
            </p>
          </Reveal>

          <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-line bg-surface p-5">
              <p className="font-mono text-3xl font-semibold text-cream">{rebuild.sites}</p>
              <p className="mt-1 text-xs tracking-[0.12em] text-muted uppercase">{say('sites')}</p>
              <p className="mt-2 text-xs text-muted/70">{say('one command, one ledger line')}</p>
            </div>
            <div className="rounded-xl border border-line bg-surface p-5">
              <p className="font-mono text-3xl font-semibold text-cream">{rebuild.first.pennies}p</p>
              <p className="mt-1 text-xs tracking-[0.12em] text-muted uppercase">{say('first run')}</p>
              <p className="mt-2 text-xs text-muted/70">{say('restart + script + rebuild')}</p>
            </div>
            <div className="rounded-xl border border-line bg-surface p-5">
              <p className="font-mono text-3xl font-semibold text-cream">{rebuild.repeat.pennies}p</p>
              <p className="mt-1 text-xs tracking-[0.12em] text-muted uppercase">{say('repeat')}</p>
              <p className="mt-2 text-xs text-muted/70">
                {say(`${rebuild.perSitePennies}p per site; the invoke and the read are the remainder`)}
              </p>
            </div>
            <div className="rounded-xl border border-line bg-surface p-5">
              <p className="font-mono text-3xl font-semibold text-cream">{rebuild.goalPennies}p</p>
              <p className="mt-1 text-xs tracking-[0.12em] text-muted uppercase">{say('target')}</p>
              <p className="mt-2 text-xs text-muted/70">{say('a scheduler removes the model messages')}</p>
            </div>
          </div>

          <Reveal preset="fade-up">
            <div className="mt-8 overflow-hidden rounded-2xl border border-line bg-surface">
              <div className="border-b border-line px-6 py-4">
                <code className="text-xs text-muted/70">{rebuild.command}</code>
              </div>
              <div className="grid gap-4 p-6 md:grid-cols-2">
                <div>
                  <p className="text-xs tracking-[0.12em] text-muted uppercase">{say('what the repeat buys')}</p>
                  <p className="mt-2 text-sm text-muted">
                    {say(
                      `All ${rebuild.sites} deploy workflows triggered on main, waited for, and recorded. The rebuild is one rotation; the remaining ${rebuild.repeat.pennies}p is the agent around it.`,
                    )}
                  </p>
                </div>
                <div className="md:border-l md:border-line md:pl-6">
                  <p className="text-xs tracking-[0.12em] text-muted uppercase">{say('the one-penny path')}</p>
                  <p className="mt-2 text-sm text-muted">
                    {say(
                      `Run the same script from launchd, cron, or a direct shell: zero model messages, ${rebuild.goalPennies} rotation, ${rebuild.goalPennies}p. The rebuild does not change; the agent leaves the loop.`,
                    )}
                  </p>
                </div>
              </div>
              <div className="border-t border-line px-6 py-4">
                <p className="text-xs text-muted/70">
                  {say(
                    `Price line ${rebuild.priceLine ?? 'unrecorded'}; a penny is $${rebuild.pennyUsd.toFixed(6)}. Measured ${rebuild.measuredAt}; source: ${rebuild.source}.`,
                  )}
                </p>
              </div>
            </div>
          </Reveal>
        </div>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
        <Reveal preset="fade-up">
          <h2 className="text-2xl font-semibold tracking-tight text-cream">
            {say('What the next agent hits')}
          </h2>
          <p className="mt-2 max-w-2xl text-muted">
            {say('The upgrade is repeatable, and so are its mistakes. A shared checklist is the cheapest rotation:')}
          </p>
        </Reveal>
        <ul className="mt-6 max-w-3xl space-y-3 text-muted">
          <li>{say('the distro channel has no fix; a source build shadows the package — declare it (A5), and expect apt to overwrite the binary')}</li>
          <li>{say('install is not restart; (deleted) is the window')}</li>
          <li>{say('h2 off is the mitigation, not the fix; re-enable it on the fixed build and re-test the product term')}</li>
          <li>{say('listen ... http2 is deprecated on 1.25.1+; use http2 on;')}</li>
          <li>{say('the API cron owns the DDNS; an API outage stops the DNS update')}</li>
          <li>{say('the cert pipeline is a set of partial isotopes; expired certs are the symptom, not the step')}</li>
        </ul>
        <p className="mt-6 max-w-2xl text-cream">
          {say('Sharing is the yield. A passing witness is sterile until it is pickled; the failures have a positive space. The pickled scenario is the reusable asset. The next agent starts from this list instead of spending the same rotations.')}
        </p>
      </section>

      <section className="mx-auto w-full max-w-6xl px-5 py-14 sm:px-8 sm:py-18">
        <Reveal preset="fade-up">
          <h2 className="text-2xl font-semibold tracking-tight text-cream">{say('The rule')}</h2>
          <p className="mt-2 max-w-2xl text-muted">
            {say(
              'A protection is a spectrum, not a flag. The trade-off is a position on two axes: the penny cost of proving the alternative, and the business cost of adopting it. The owner decides; the critic records the price and the revisit.',
            )}
          </p>
          <p className="mt-6 max-w-2xl text-lg leading-8 text-cream">
            {say('A wheat penny is still a penny in any plane. The wheat is the need the alternative costs.')}
          </p>
        </Reveal>
      </section>

      <footer className="border-t border-line/70">
        <div className="mx-auto flex w-full max-w-6xl flex-col gap-4 px-5 py-10 sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <div className="flex items-center gap-3">
            <WheatPenny size={22} />
            <p className="text-sm text-cream">{say('the pitch — a price in pennies')}</p>
          </div>
          <div className="flex flex-wrap items-center gap-x-5 gap-y-2 text-xs text-muted">
            <span>AGPL-3.0-only</span>
            <a href="#/" className="underline decoration-line underline-offset-4 hover:text-cream">
              {say('home')}
            </a>
          </div>
        </div>
      </footer>
    </div>
  )
}
