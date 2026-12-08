// page: match — one game: the TipOff prediction (and the result once played), the two
// teams side by side, and every meeting between them in the data.

/** The numbers the model looks at, for both teams, as they stand today. */
function versusTable(home, away) {
  const H = STANDING[home] || {}, A = STANDING[away] || {};
  const per = (r, k) => (r.gp ? (r[k] / r.gp).toFixed(1) : '–');
  const row = (label, a, b, info) => h('tr', null, h('th', {scope: 'row'}, label, info ? infoDot(info) : null), h('td', null, a), h('td', null, b));
  return h('table', {class: 'versus'},
    h('thead', null, h('tr', null, h('td'), h('th', {scope: 'col'}, tlink(home)), h('th', {scope: 'col'}, tlink(away)))),
    h('tbody', null,
      row(T('Θέση', 'Position'), H.pos ? ordinal(H.pos) : '–', A.pos ? ordinal(A.pos) : '–'),
      row(T('Νίκες-ήττες', 'Wins-losses'), record(home) || '–', record(away) || '–'),
      row('Elo', H.elo ?? '–', A.elo ?? '–', 'elo'),
      row(T('Φόρμα', 'Form'), formChips(H.form || []), formChips(A.form || []), 'form'),
      row(T('Πόντοι υπέρ ανά αγώνα', 'Points for per game'), per(H, 'pf'), per(A, 'pf')),
      row(T('Πόντοι κατά ανά αγώνα', 'Points against per game'), per(H, 'pa'), per(A, 'pa'))));
}

/** A played game: the final score next to the model's call, and how close it was. */
function scoreBoxes(g) {
  const o = outcome(g), pk = g.pick;
  return h('div', null,
    h('div', {class: 'match-score'},
      h('div', {class: 'box'}, h('small', null, T('Αποτέλεσμα', 'Result')), h('b', null, `${g.hs}–${g.as}`), h('span', null, T('Νίκη: ', 'Won by ') + tn(winnerOf(g)))),
      h('div', {class: 'box' + (o ? (o.ok ? ' ok' : ' bad') : '')}, h('small', null, T('Πρόβλεψη', 'Prediction')),
        pk ? h('b', null, `${pk.phs}–${pk.pas}`) : h('b', {class: 'muted'}, '–'),
        pk ? h('span', null, `${tn(pk.w)} ${pctProb(favProb(pk))}`) : h('span', {class: 'muted'}, T('χωρίς πρόβλεψη', 'no prediction')))),
    o ? h('div', {class: 'match-verdict'}, verdict(o.ok), o.hit ? hitBadge(o.prob) : null, o.sharp ? sharpBadge(o.err) : null,
      h('span', {class: 'muted'}, T(`απόκλιση διαφοράς ${o.err} π.`, `margin error ${o.err} pts`))) : null);
}

pages.match = ({key}) => {
  const {g, p} = MATCHES.get(key);
  const m = g || p, home = m.home, away = m.away;
  const when = [fullDate(m.d), p?.t, roundOf(m.d).label, venueOf(home) && `📍 ${venueOf(home)}`].filter(Boolean).join(' · ');
  const meetings = played.filter(x => x !== g && ((x.home === home && x.away === away) || (x.home === away && x.away === home)));
  const shareText = p
    ? T(`${tn(home)} – ${tn(away)}: πρόβλεψη TipOff ${p.phs}–${p.pas}, ${tn(p.w)} ${pctProb(favProb(p))}`,
      `${tn(home)} – ${tn(away)}: TipOff prediction ${p.phs}–${p.pas}, ${tn(p.w)} ${pctProb(favProb(p))}`)
    : T(`${tn(home)} – ${tn(away)} ${g.hs}–${g.as}` + (g.pick ? ` · πρόβλεψη TipOff ${g.pick.phs}–${g.pick.pas} ${outcome(g).ok ? '✓' : '✗'}` : ''),
      `${tn(home)} – ${tn(away)} ${g.hs}–${g.as}` + (g.pick ? ` · TipOff prediction ${g.pick.phs}–${g.pick.pas} ${outcome(g).ok ? '✓' : '✗'}` : ''));
  // Share buttons under the prediction (user's call, 30/11/2026), not in the banner.
  const share = () => h('div', {class: 'match-share'}, shareBar(shareText, T('Μοιράσου αυτή την πρόβλεψη!', 'Share this prediction!')));
  const main = p
    ? h('div', {class: 'grid-2'},
      h('section', {class: 'panel'}, sectionHead(T('Η πρόβλεψη του TipOff', 'The TipOff prediction'), T('καταγράφεται πριν από το τζάμπολ', 'recorded before tip-off'), infoDot('prob')), predCard(p, false), share()),
      h('section', {class: 'panel'}, sectionHead(T('Οι δύο ομάδες σήμερα', 'The two teams today'), T('τα στοιχεία που βλέπει το μοντέλο', 'what the model looks at')),
        versusTable(home, away),
        h('p', {class: 'foot-note'}, T(`Το μοντέλο περιμένει διαφορά ${signed(p.margin)} πόντων για τον γηπεδούχο. Συνήθως το τελικό αποτέλεσμα πέφτει μέσα σε ±${p.band} πόντους από αυτή.`,
          `The model expects a home margin of ${signed(p.margin)} points. The final margin usually lands within ±${p.band} points of it.`))))
    : h('section', {class: 'panel'}, sectionHead(T('Αποτέλεσμα και πρόβλεψη', 'Result and prediction'), T('η πρόβλεψη έγινε πριν από τον αγώνα', 'the prediction was made before the game'), infoDot('acc')), scoreBoxes(g), share());
  return [
    pageBanner(`${tn(home)} – ${tn(away)}`, when, null, null, [home, away]),
    main,
    h('section', {class: 'panel'}, sectionHead(T('Μεταξύ τους', 'Head to head'), T('όλα τα παιχνίδια τους στα δεδομένα μας', 'all their games in our data')),
      meetings.length ? resultsTable(meetings) : h('p', {class: 'empty'}, T('Δεν έχουν αντιμετωπιστεί ακόμα στα δεδομένα μας.', 'They haven\'t met yet in our data.'))),
    h('div', {class: 'match-links'}, tlink(home, 22), tlink(away, 22), h('a', {class: 'btn btn-ghost', href: url('schedule')}, T('Όλο το πρόγραμμα →', 'Full schedule →'))),
  ];
};
