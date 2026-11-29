// page: standings — full sortable table, Elo bars, Elo over time.

pages.standings = () => [
  pageBanner(T('Βαθμολογία', 'Standings'), T(`${roundNo - 1} ${roundNo === 2 ? 'αγωνιστική' : 'αγωνιστικές'} · Κάντε κλικ στις επικεφαλίδες για ταξινόμηση`, `${roundNo - 1} round${roundNo === 2 ? '' : 's'} · click a heading to sort`)),
  h('section', {class: 'panel'}, sectionHead(T('Πίνακας', 'Table'), T(`${season} · σειρά με ποσοστό νικών, στην ισοβαθμία τα μεταξύ τους · Ν-Η = νίκες-ήττες`, `${season} · ranked by win percentage, ties by head-to-head · W-L = wins-losses`), infoDot('form')),
    h('p', {class: 'foot-note'}, T('Η βαθμολογία βγαίνει μόνο από τα φετινά αποτελέσματα, χωρίς τυχόν αφαιρέσεις βαθμών λόγω ποινών.', 'The standings use only this season\'s results, without any point deductions for penalties.')),
    standingsTable(false),
    h('p', {class: 'foot-note'}, T('Η σειρά καθορίζεται από το ποσοστό νικών. Όταν ομάδες ισοβαθμούν, μετρούν πρώτα οι νίκες και η διαφορά πόντων στα μεταξύ τους παιχνίδια, όπως στην επίσημη βαθμολογία, και μετά η συνολική διαφορά πόντων. Τα playoffs δεν μπαίνουν στη βαθμολογία.', 'The order is set by win percentage. Between teams level on it, the games among them count first (wins, then point difference), as in the official standings, then the overall point difference. Playoff games are left out.'))),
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
