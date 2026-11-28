// page: about — what this is, how it works, disclaimer.

pages.about = () => {
  const conf = confidentPicks(), confOk = conf.filter(g => outcome(g).ok).length;
  return [
    pageBanner(T('Σχετικά', 'About'), T('Ένα ανεξάρτητο εργαλείο προβλέψεων για την Stoiximan Basket League, χτισμένο με δεδομένα και διαφάνεια.', 'An independent prediction tool for the Stoiximan Basket League, built on data and transparency.')),
    h('section', {class: 'panel'}, h('div', {class: 'about-hero-grid'},
      h('div', {class: 'howto'},
        h('h2', {style: 'margin-bottom:10px'}, T(`Τι είναι το ${BRAND.name}`, `What ${BRAND.name} is`)),
        h('p', null, h('b', null, `${BRAND.name} · ${BRAND.tagline}.`), T(` ${BRAND.slogan} Το όνομα TipOff σημαίνει «τζάμπολ», δηλαδή την έναρξη του αγώνα. Οι προβλέψεις δημοσιεύονται πριν από αυτόν.`, ` ${BRAND.slogan} The tip-off is the jump ball that starts a game, and the predictions are published before it.`)),
        h('p', null, T(`Πριν από κάθε αγωνιστική, το ${BRAND.name} υπολογίζει την πιθανότητα νίκης και εκτιμά το σκορ κάθε αγώνα. Μετά τον αγώνα, συγκρίνουμε την πρόβλεψη με το αποτέλεσμα. Την καταγράφουμε πριν από το τζάμπολ, ώστε να μην μπορεί να αλλάξει εκ των υστέρων.`, `Before each round, ${BRAND.name} estimates the score and win probability for every game. Afterwards, we compare the prediction with the result. Predictions are recorded before tip-off so they can't be changed later.`)),
        h('p', null, T('Οι προβλέψεις βασίζονται στα διαθέσιμα στατιστικά: στη δύναμη των ομάδων (Elo), στη φόρμα και στην έδρα. Δεν λαμβάνουν υπόψη παράγοντες που λείπουν από τα δεδομένα, όπως οι τραυματισμοί.', 'Predictions use the available statistics: team strength (Elo), form and home court. They cannot account for factors missing from the data, such as injuries.')),
        h('div', {class: 'pill-list'}, [T('Βαθμολογία Elo', 'Elo ratings'), T('Αξιολόγηση σε παλιότερους αγώνες', 'Tested on past games'), T('Βαθμονομημένες πιθανότητες', 'Calibrated probabilities'), T('Ανοιχτή μεθοδολογία', 'Open method'), T('Χωρίς στοιχήματα', 'No betting')].map(t => h('span', {class: 'pill'}, t)))),
      h('div', {class: 'kpis', style: 'grid-template-columns:1fr 1fr'},
        kpi(T('Αγώνες στο ιστορικό', 'Games in history'), String(played.length), T(`${season} + προηγούμενη σεζόν`, `${season} + previous season`), {count: {to: played.length}}),
        kpi(T('Ακρίβεια', 'Accuracy'), pct(M.acc), T('σε αγώνες εκτός των δεδομένων εκπαίδευσης', 'on games outside the training data'), {count: {to: Math.round(M.acc * 100), fmt: 'pct'}, info: 'acc'}),
        kpi(T('🔥 Υψηλή πιθανότητα', '🔥 High confidence'), conf.length ? `${confOk}/${conf.length}` : '–', T('≥ 80% και σωστές', '≥ 80% and correct'), {gold: true}),
        kpi(T('Ομάδες', 'Teams'), String(TEAMS.length), `Basket League ${season}`, {count: {to: TEAMS.length}})))),
    h('section', null, sectionHead(T('Πώς δουλεύει, σε 4 βήματα', 'How it works, in 4 steps'), null, h('a', {href: url('model', 'how')}, T('Λεπτομέρειες →', 'Details →'))), howTab()[0]),
    h('section', {class: 'panel howto'}, sectionHead(T('Δήλωση αποποίησης ευθύνης', 'Disclaimer')),
      h('p', null, T('Ανεξάρτητη, μη επίσημη εφαρμογή. Δεν έχει σχέση με την ΕΣΑΚΕ, τη Stoiximan ή τις ομάδες. Τα λογότυπα και τα ονόματα ανήκουν στους κατόχους τους.', 'An independent, unofficial app. It has no connection with ESAKE, Stoiximan or the clubs. Logos and names belong to their owners.')),
      h('p', null, h('b', null, T('Δεν είναι συμβουλή στοιχηματισμού.', 'This is not betting advice.')), T(' Οι πιθανότητες είναι εκτιμήσεις με αβεβαιότητα: ένα «80%» σημαίνει ότι περίπου 1 στις 5 φορές θα χάσει το φαβορί.', ' The probabilities are uncertain estimates: "80%" means the favourite will lose about 1 time in 5.'))),
  ];
};
