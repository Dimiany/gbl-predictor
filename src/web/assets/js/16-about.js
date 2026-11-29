// page: about — what this is, how it works, disclaimer.

pages.about = () => {
  const conf = confidentPicks(), confOk = conf.filter(g => outcome(g).ok).length;
  return [
    pageBanner(T('Σχετικά', 'About'), T('Ένα ανεξάρτητο εργαλείο προβλέψεων για τη Stoiximan Basket League, που δείχνει ανοιχτά πόσο συχνά πέφτει μέσα.', 'An independent prediction tool for the Stoiximan Basket League that shows openly how often it gets it right.')),
    h('section', {class: 'panel'}, h('div', {class: 'about-hero-grid'},
      h('div', {class: 'howto'},
        h('h2', {style: 'margin-bottom:10px'}, T(`Τι είναι το ${BRAND.name}`, `What ${BRAND.name} is`)),
        h('p', null, h('b', null, `${BRAND.name} · ${BRAND.tagline}.`), T(` Το TipOff κάνει προβλέψεις για το ελληνικό πρωτάθλημα μπάσκετ (GBL). Για κάθε αγώνα εκτιμά το σκορ και την πιθανότητα νίκης για κάθε ομάδα, με βάση τα προηγούμενα αποτελέσματα, τη φόρμα και την έδρα.`, ` TipOff predicts games in the Greek Basketball League (GBL). For each game, it estimates the score and each team's chance of winning based on past results, recent form and home-court advantage.`)),
        h('p', null, T('Καταγράφουμε κάθε πρόβλεψη πριν από το τζάμπολ και μετά τη συγκρίνουμε με το τελικό αποτέλεσμα. Προς το παρόν, το TipOff καλύπτει μόνο τη GBL.', 'We record every prediction before tip-off and compare it with the final score afterwards. For now, TipOff covers only the GBL.')),
        h('div', {class: 'pill-list'}, [T('Βαθμολογία Elo', 'Elo ratings'), T('Αξιολόγηση σε παλιότερους αγώνες', 'Tested on past games'), T('Ελεγμένες πιθανότητες', 'Tested probabilities'), T('Ανοιχτή μεθοδολογία', 'Open method'), T('Χωρίς στοιχήματα', 'No betting')].map(t => h('span', {class: 'pill'}, t)))),
      h('div', {class: 'kpis', style: 'grid-template-columns:1fr 1fr'},
        kpi(T('Αγώνες στο ιστορικό', 'Games in history'), String(played.length), T(`${season} + προηγούμενη σεζόν`, `${season} + previous season`), {count: {to: played.length}}),
        kpi(T('Ακρίβεια', 'Accuracy'), pct(M.acc), T('σε αγώνες που το μοντέλο δεν είχε δει', 'on games the model hadn\'t seen'), {count: {to: Math.round(M.acc * 100), fmt: 'pct'}, info: 'acc'}),
        kpi(T('🔥 Υψηλή πιθανότητα', '🔥 High confidence'), conf.length ? `${confOk}/${conf.length}` : '–', T('≥ 80% και σωστές', '≥ 80% and correct'), {gold: true}),
        kpi(T('Ομάδες', 'Teams'), String(TEAMS.length), `Basket League ${season}`, {count: {to: TEAMS.length}})))),
    h('section', null, sectionHead(T('Πώς δουλεύει, σε 4 βήματα', 'How it works, in 4 steps'), null, h('a', {href: url('model', 'how')}, T('Λεπτομέρειες →', 'Details →'))), howTab()[0]),
    h('section', {class: 'panel howto'}, sectionHead(T('Αποποίηση ευθύνης', 'Disclaimer')),
      h('p', null, T('Ανεξάρτητη, μη επίσημη εφαρμογή. Δεν έχει σχέση με την ΕΣΑΚΕ, τη Stoiximan ή τις ομάδες. Τα λογότυπα και τα ονόματα ανήκουν στους κατόχους τους.', 'An independent, unofficial app. It has no connection with ESAKE, Stoiximan or the clubs. Logos and names belong to their owners.')),
      h('p', null, h('b', null, T('Δεν είναι συμβουλή στοιχηματισμού.', 'This is not betting advice.')), T(' Οι πιθανότητες είναι εκτιμήσεις με αβεβαιότητα: ένα «80%» σημαίνει ότι περίπου 1 στις 5 φορές θα χάσει το φαβορί.', ' The probabilities are uncertain estimates: "80%" means the favourite will lose about 1 time in 5.'))),
  ];
};
