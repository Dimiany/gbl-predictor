// page: standings — full sortable table, Elo bars, Elo over time.

pages.standings = () => [
  pageBanner(T('Βαθμολογία', 'Standings'), T(`${roundNo - 1} ${roundNo === 2 ? 'αγωνιστική' : 'αγωνιστικές'} · Κάντε κλικ στις επικεφαλίδες για ταξινόμηση`, `${roundNo - 1} round${roundNo === 2 ? '' : 's'} · click a heading to sort`)),
  h('section', {class: 'panel'}, sectionHead(T('Πίνακας', 'Table'), T(`${season} · σειρά με ποσοστό νικών, μετά διαφορά πόντων · Ν-Η = νίκες-ήττες`, `${season} · ranked by win percentage, then point difference · W-L = wins-losses`), infoDot('form')),
    h('p', {class: 'foot-note'}, T('Η βαθμολογία περιλαμβάνει προς το παρόν μόνο τα αποτελέσματα της τρέχουσας σεζόν. Δεν υπολογίζονται τυχόν διοικητικές ποινές αφαίρεσης βαθμών.', 'For now, the standings include only results from the current season. Any administrative point deductions are not included.')),
    standingsTable(false),
    h('p', {class: 'foot-note'}, T('Η σειρά καθορίζεται πρώτα από το ποσοστό νικών και έπειτα από τη διαφορά πόντων. Στην επίσημη βαθμολογία, οι ισοβαθμίες κρίνονται και από τα αποτελέσματα μεταξύ των ομάδων.', 'The order is set by win percentage first, then by point difference. In the official standings, ties are also decided by head-to-head results.'))),
  h('div', {class: 'grid-2-even'},
    h('section', {class: 'panel'}, sectionHead('Elo', T('δύναμη σε σχέση με το 1500', 'strength relative to 1500'), infoDot('elo')), h('div', {class: 'chart', 'data-chart': 'bars'}),
      h('p', {class: 'foot-note'}, T('Κάντε κλικ σε μια μπάρα για να δείτε τη σελίδα της ομάδας.', 'Click a bar for the team page.'))),
    h('section', {class: 'panel'}, sectionHead(T('Εξέλιξη Elo', 'Elo over time'), T(`${tn(state.focus)} με μπλε · οι υπόλοιπες με γκρι`, `${tn(state.focus)} in blue · the rest in grey`)), h('div', {class: 'chart', 'data-chart': 'lines', 'data-team': state.focus}),
      eloTable())),
];

/** Text twin of the Elo charts: start / peak / low / now for the current season. */
function eloTable() {
  const rows = TEAMS.map(team => {
    const segs = D.elo_history[team] || [], vals = (segs[segs.length - 1] || []).map(p => p[1]);
    return vals.length ? {team, start: vals[0], hi: Math.max(...vals), lo: Math.min(...vals), now: vals[vals.length - 1]} : null;
  }).filter(Boolean);
  return h('details', null, h('summary', null, T('Elo ανά σεζόν', 'Season Elo table')), table([
    {label: T('Ομάδα', 'Team'), sticky: 1, sort: r => tn(r.team), render: r => tlink(r.team)},
    {label: T('Αρχικό', 'Start'), title: T('Elo στην αρχή της σεζόν', 'Elo at the start of the season'), num: true, sort: r => r.start, render: r => Math.round(r.start)},
    {label: T('Μέγιστο', 'Peak'), title: T('Υψηλότερο Elo στη σεζόν', 'Highest Elo this season'), num: true, sort: r => r.hi, render: r => Math.round(r.hi)},
    {label: T('Ελάχιστο', 'Low'), title: T('Χαμηλότερο Elo στη σεζόν', 'Lowest Elo this season'), num: true, sort: r => r.lo, render: r => Math.round(r.lo)},
    {label: T('Τρέχον', 'Current'), title: T('Τρέχον Elo', 'Current Elo'), num: true, sort: r => r.now, render: r => Math.round(r.now)},
  ], rows, {sortIdx: 4, dir: -1}));
}
