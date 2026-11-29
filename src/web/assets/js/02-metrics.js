// metrics — plain-Greek (and plain-English) explanations of every number on the site.
// Used by the ⓘ buttons (tooltip + link) and by the guide tab on the Model page.

const M = D.model;

/** key -> {icon, title, short (tooltip), long (guide), good? (how to read it), now()} */
const METRICS = {
  acc: {
    icon: '🎯', title: T('Ακρίβεια νικητή', 'Winner accuracy'),
    short: T('Πόσες φορές κέρδισε η ομάδα που το μοντέλο θεωρούσε πιθανότερη νικήτρια.', 'How often the team the model favoured actually won.'),
    long: T('Σε κάθε αγώνα, το μοντέλο δίνει πιθανότητα νίκης και στις δύο ομάδες. Μετράμε πόσες φορές κέρδισε εκείνη με τη μεγαλύτερη πιθανότητα. Η πρόβλεψη κάθε αγώνα βασίζεται μόνο σε αποτελέσματα προηγούμενων αγώνων.',
      'For each game, the model gives both teams a chance of winning. This measures how often the team with the higher chance actually won. Each prediction uses only results from earlier games.'),
    good: T(`Το 50% είναι σαν να διαλέγουμε νικητή στην τύχη. Για σύγκριση, η γηπεδούχος κερδίζει το ${pct(M.home_rate)} των αγώνων. Σε περίπου 120 αγώνες, μικρές διαφορές μπορεί να είναι τυχαίες.`,
      `A random pick gets about 50% right. For comparison, the home team wins ${pct(M.home_rate)} of games. Across about 120 games, small differences can be down to chance.`),
    now: () => pct(M.acc),
  },
  hit: {
    icon: '🔥', title: T('Μεγάλα φαβορί που κέρδισαν', 'Strong favourites that won'),
    short: T(`Προβλέψεις όπου το φαβορί είχε πιθανότητα νίκης ≥ ${HIT_THRESHOLD * 100}% και κέρδισε.`, `Predictions where the favourite had a ≥ ${HIT_THRESHOLD * 100}% chance of winning and won.`),
    long: T(`Πόσο συχνά κερδίζει το φαβορί όταν το μοντέλο τού δίνει πιθανότητα νίκης ≥ ${HIT_THRESHOLD * 100}%; Αυτές οι επιτυχίες σημειώνονται με τη φλόγα 🔥 στο site. Αν το μοντέλο υπολογίζει σωστά τις πιθανότητες, περίπου 8–9 από τις 10 τέτοιες προβλέψεις πρέπει να είναι σωστές.`,
      `How often does the favourite win when the model gives it a ≥ ${HIT_THRESHOLD * 100}% chance? These hits carry the flame 🔥 across the site. If the model's probabilities are right, about 8–9 in 10 of these predictions should come true.`),
    now: () => { const c = confidentPicks(); return c.length ? `${c.filter(g => outcome(g).ok).length}/${c.length}` : '–'; },
  },
  record: {
    icon: '📒', title: T('Προβλέψεις πριν από τους αγώνες', 'Pre-game prediction record'),
    short: T('Κάθε πρόβλεψη αποθηκεύεται πριν την έναρξη του αγώνα και ελέγχεται μετά τη λήξη.', 'Every prediction is saved before tip-off and checked after the final whistle.'),
    long: T('Πριν από κάθε αγώνα, αποθηκεύουμε την πρόβλεψη και την ημερομηνία της. Μετά τη λήξη, τη συγκρίνουμε με το τελικό αποτέλεσμα. Η πρόβλεψη μένει όπως ήταν πριν από το τζάμπολ.',
      'Before each game, we save the prediction and its date. After the game, we compare it with the final score. The prediction stays as it was before tip-off.'),
    good: T('Όσο προστίθενται αγώνες, έχουμε καλύτερη εικόνα για το πόσο συχνά βρίσκει το μοντέλο τον νικητή. Με λίγους αγώνες, κάθε αποτέλεσμα επηρεάζει περισσότερο το ποσοστό.', 'As more games are added, the record gives a clearer picture of how often the model gets the winner right. With only a few games, each result can move the percentage more.'),
    now: () => { const g = preGameLog.filter(r => r.ok !== null); return g.length ? `${g.filter(r => r.ok).length}/${g.length}` : '–'; },
  },
  season: {
    icon: '📅', title: T('Τρέχουσα σεζόν', 'This season'),
    short: T('Σε πόσους από τους φετινούς αγώνες το μοντέλο βρήκε τον νικητή.', 'How many of this season\'s games the model called the winner of.'),
    long: T('Κάθε φετινός αγώνας που έχει παιχτεί, με την πρόβλεψη που είχε βγάλει το μοντέλο γι’ αυτόν. Κάθε πρόβλεψη βγαίνει μόνο από τους αγώνες που είχαν παιχτεί πριν από αυτόν.',
      'Every game played this season, with the prediction the model made for it. Each prediction uses only the games played before it.'),
    good: T('Μεγαλώνει με κάθε αγωνιστική. Στις πρώτες αγωνιστικές ένας αγώνας αλλάζει πολύ το ποσοστό.', 'It grows with every round. In the first rounds a single game moves the percentage a lot.'),
    now: () => seasonLog.length ? `${seasonLog.filter(r => r.ok).length}/${seasonLog.length}` : '–',
  },
  totalmae: {
    icon: 'Σ', title: T('Σφάλμα συνολικού σκορ', 'Total-points error'),
    short: T('Η μέση διαφορά ανάμεσα στο προβλεπόμενο άθροισμα πόντων και στο πραγματικό.', 'The average gap between the predicted and the actual combined score.'),
    long: T('Για κάθε αγώνα, προσθέτουμε τους πόντους των δύο ομάδων στην πρόβλεψη και στο αποτέλεσμα. Το σφάλμα είναι η απόσταση ανάμεσα στα δύο σύνολα, ανεξάρτητα από το ποια ομάδα σκόραρε τους πόντους. Για παράδειγμα, 169 αντί για 194 σημαίνει σφάλμα 25 πόντων.',
      'For each game we add up both teams\' points, in the prediction and in the result. The error is the gap between the two totals, whichever team scored the points. For example, 169 instead of 194 is an error of 25 points.'),
    good: T('Όσο μικρότερο, τόσο πιο κοντά ήταν το προβλεπόμενο συνολικό σκορ. Δεν δείχνει αν προβλέφθηκε σωστά ο νικητής.', 'The smaller, the closer the predicted total. It says nothing about whether the winner was right.'),
    now: () => T(`${M.total_mae} πόντοι`, `${M.total_mae} points`),
  },
  mae: {
    icon: '📏', title: T('Μέση απόκλιση διαφοράς (MAE)', 'Average margin error (MAE)'),
    short: T('Πόσους πόντους απέχει κατά μέσο όρο η προβλεπόμενη διαφορά από την πραγματική.', 'How many points, on average, the predicted margin is from the real one.'),
    long: T('Αν το μοντέλο λέει «γηπεδούχος +6» και τελειώνει +10, το σφάλμα είναι 4. Ο μέσος όρος αυτών των σφαλμάτων είναι το MAE. Ακόμα και οι προβλέψεις των στοιχηματικών εταιρειών πέφτουν έξω κατά ~10 πόντους κατά μέσο όρο.',
      'If the model says "home +6" and the game ends +10, the error is 4. The average of these errors is the MAE. Even bookmaker lines are about 10 points off on average.'),
    good: T('Κάτω από 10 = πολύ καλό. 10–12 = καλό. Πάνω από 13 = αδύναμο.', 'Under 10 = very good. 10–12 = good. Over 13 = weak.'),
    now: () => T(`${M.margin_mae} πόντοι`, `${M.margin_mae} points`),
  },
  logloss: {
    icon: '⚖️', title: 'Log-loss',
    short: T('Μετρά πόσο αξιόπιστες είναι οι πιθανότητες. Τιμωρεί αυστηρά το «σίγουρο» λάθος.', 'Measures how reliable the probabilities are. Confident mistakes are punished hardest.'),
    long: T('Αν το μοντέλο δώσει 90% πιθανότητα σε μια ομάδα που τελικά χάνει, το log-loss θεωρεί το λάθος πολύ μεγαλύτερο απ’ ό,τι αν είχε δώσει 55%. Έτσι βλέπουμε αν οι πιθανότητες ήταν σωστά υπολογισμένες, όχι μόνο αν το μοντέλο βρήκε τον νικητή.',
      'If the model gives a team a 90% chance and it loses, log-loss treats that as a much bigger mistake than a 55% prediction. This shows whether the probabilities were well judged, not just whether the model picked the winner.'),
    good: T(`0.693 = πάντα 50/50. Κάτω από 0.60 = χρήσιμες πιθανότητες. Κάτω από 0.50 = πολύ καλές. Elo μόνο: ${fx(M.elo_ll)}.`, `0.693 = always 50/50. Under 0.60 = useful probabilities. Under 0.50 = very good. Elo alone: ${fx(M.elo_ll)}.`),
    now: () => fx(M.ll),
  },
  brier: {
    icon: '🧮', title: 'Brier score',
    short: T('Μέσο τετραγωνικό σφάλμα των πιθανοτήτων (0 = τέλειο).', 'Mean squared error of the probabilities (0 = perfect).'),
    long: T('Για κάθε αγώνα: (πιθανότητα − αποτέλεσμα)², όπου αποτέλεσμα 1 αν κέρδισε ο γηπεδούχος, αλλιώς 0. Πιο «ήπιο» από το log-loss, αλλά μετράει το ίδιο πράγμα.',
      'For each game: (probability − result)², where the result is 1 if the home team won, otherwise 0. Gentler than log-loss, but it measures the same thing.'),
    good: T(`0.25 = πάντα 50/50. Κάτω από 0.20 = καλό. Elo μόνο: ${fx(M.elo_brier)}.`, `0.25 = always 50/50. Under 0.20 = good. Elo alone: ${fx(M.elo_brier)}.`),
    now: () => fx(M.brier),
  },
  r2: {
    icon: '📈', title: T('R² διαφοράς πόντων', 'Point-margin R²'),
    short: T('Δείχνει αν το μοντέλο προβλέπει τη διαφορά πόντων καλύτερα από μια πρόβλεψη που δίνει πάντα τη μέση διαφορά.', 'Shows whether the model predicts point margins better than a baseline that always predicts the average margin.'),
    long: T('Το R² συγκρίνει τις προβλεπόμενες διαφορές πόντων με τις πραγματικές. Το 1 σημαίνει τέλειες προβλέψεις. Το 0 σημαίνει ότι το μοντέλο δεν είναι καλύτερο από το να προέβλεπε κάθε φορά τη μέση διαφορά. Τιμή κάτω από 0 σημαίνει ότι τα πάει χειρότερα από αυτή τη βασική πρόβλεψη.',
      'R² compares predicted point margins with the actual margins. A score of 1 means perfect predictions. A score of 0 means the model is no better than always predicting the average margin. Below 0 means it performs worse than that baseline.'),
    good: M.margin_r2 >= 0
      ? T(`Στο app, το R² υπολογίζεται με walk-forward, σε αγώνες που δεν χρησιμοποιήθηκαν για την εκπαίδευση του μοντέλου. Η τρέχουσα τιμή (${fx(M.margin_r2, 2)}) σημαίνει ότι οι αριθμοί εξηγούν περίπου το ${Math.round(M.margin_r2 * 100)}% από το «με πόσο θα κερδίσει». Το υπόλοιπο είναι το απρόβλεπτο του παιχνιδιού. Δεν είναι ποσοστό σωστών προβλέψεων. Δείτε το μαζί με το MAE, που δείχνει το μέσο λάθος σε πόντους.`, `In the app, R² is calculated with walk-forward testing on games not used to train the model. The current value (${fx(M.margin_r2, 2)}) means the numbers explain about ${Math.round(M.margin_r2 * 100)}% of "by how much" a team wins. The rest is the game's unpredictability. It is not a percentage of correct predictions. Read it alongside MAE, which shows the average error in points.`)
      : T(`Στο app, το R² υπολογίζεται με walk-forward, σε αγώνες που δεν χρησιμοποιήθηκαν για την εκπαίδευση του μοντέλου. Η τρέχουσα τιμή (${fx(M.margin_r2, 2)}) σημαίνει ότι το μοντέλο τα πήγε χειρότερα από το να προέβλεπε πάντα τη μέση διαφορά. Δεν είναι ποσοστό σωστών προβλέψεων. Δείτε το μαζί με το MAE, που δείχνει το μέσο λάθος σε πόντους.`, `In the app, R² is calculated with walk-forward testing on games not used to train the model. The current value (${fx(M.margin_r2, 2)}) means the model did worse than always predicting the average margin. It is not a percentage of correct predictions. Read it alongside MAE, which shows the average error in points.`),
    now: () => fx(M.margin_r2, 2),
  },
  elo: {
    icon: '🏆', title: 'Elo',
    short: T('Βαθμός δύναμης κάθε ομάδας. Μέσος όρος 1500.', 'A strength rating for each team. The average is 1500.'),
    long: T('Το Elo κάθε ομάδας αλλάζει μετά από κάθε αγώνα, ανάλογα με το αποτέλεσμα και την απόδοσή της.', 'Each team\'s Elo changes after every game, depending on the result and how it played.'),
    good: T('Διαφορά 100 πόντων ≈ 64% πιθανότητα νίκης για τον ισχυρότερο σε ουδέτερο γήπεδο.', 'A 100-point gap ≈ a 64% chance of winning for the stronger team on a neutral court.'),
    now: () => T(`${Math.max(...D.standings.map(r => r.elo))} · υψηλότερο Elo`, `${Math.max(...D.standings.map(r => r.elo))} · highest Elo`),
  },
  prob: {
    icon: '🎲', title: T('Πιθανότητα νίκης', 'Win probability'),
    short: T('Πόσο πιθανό είναι να κερδίσει κάθε ομάδα.', 'How likely each team is to win.'),
    long: T(`Το μοντέλο προβλέπει τη διαφορά πόντων και τη μετατρέπει σε πιθανότητα με την κανονική κατανομή (σ = ${M.sigma} πόντοι). Διαφορά +6 ≈ 69%, +12 ≈ 83%, +20 ≈ 95%. Το σκορ και η πιθανότητα βγαίνουν από τον ίδιο αριθμό, γι' αυτό συμφωνούν πάντα.`,
      `The model predicts the point margin and turns it into a probability with the normal distribution (σ = ${M.sigma} points). A margin of +6 ≈ 69%, +12 ≈ 83%, +20 ≈ 95%. The score and the probability come from the same number, so they always agree.`),
    good: T('Κάτω από 60% = ανοιχτός αγώνας. 60–80% = φαβορί. Πάνω από 80% = μεγάλο φαβορί 🔒. Αν κερδίσει, παίρνει τη φλόγα 🔥.', 'Under 60% = an open game. 60–80% = a favourite. Over 80% = a strong favourite 🔒. If it wins, it gets the flame 🔥.'),
    now: () => `σ = ${M.sigma}`,
  },
  band: {
    icon: '↔️', title: T('± πόντοι', '± points'),
    short: T('Το εύρος αβεβαιότητας γύρω από το προβλεπόμενο σκορ.', 'The uncertainty range around the predicted score.'),
    long: T('Το «89–79 ±13» σημαίνει ότι η διαφορά των 10 πόντων είναι η καλύτερη εκτίμηση, αλλά κατά κανόνα το πραγματικό αποτέλεσμα πέφτει μέσα σε ±13 πόντους από αυτήν.',
      '"89–79 ±13" means a 10-point margin is the best estimate, but the real result usually lands within ±13 points of it.'),
    good: T('Δεν είναι λάθος του μοντέλου: είναι ο θόρυβος του αθλήματος.', 'This isn\'t the model failing: it\'s the noise of the sport.'),
    now: () => `±${Math.round(M.margin_rmse)}`,
  },
  calibration: {
    icon: '🧭', title: T('Βαθμονόμηση', 'Calibration'),
    short: T('Όταν το μοντέλο λέει 70%, κερδίζει το φαβορί ~70% των φορών;', 'When the model says 70%, does the favourite win ~70% of the time?'),
    long: T('Οι αγώνες ομαδοποιούνται ανά πιθανότητα (50–60%, 60–70%, …) και συγκρίνεται η μέση πρόβλεψη με το πραγματικό ποσοστό νικών. Όσο πιο κοντά είναι τα σημεία στη διαγώνιο, τόσο περισσότερο οι προβλεπόμενες πιθανότητες συμφωνούν με τα αποτελέσματα.',
      'Games are grouped by probability (50–60%, 60–70%, …) and the average prediction is compared with how often the favourite actually won. The closer the points are to the diagonal, the better the probabilities match the results.'),
    good: T('Πάνω από τη διαγώνιο: στην πράξη κερδίζουν συχνότερα τα φαβορί απ’ όσο εκτιμά το μοντέλο. Κάτω από τη διαγώνιο: το μοντέλο δίνει υπερβολικά υψηλές πιθανότητες.',
      'Above the diagonal: favourites win more often than the model expects. Below it: the model\'s probabilities are too high.'),
    now: () => T(`${M.n_test} αγώνες`, `${M.n_test} games`),
  },
  walkforward: {
    icon: '⏩', title: T('Αξιολόγηση με παλιότερους αγώνες', 'Testing on past games'),
    short: T('Κάθε αγώνας προβλέπεται με βάση μόνο τα αποτελέσματα που είχαν προηγηθεί.', 'Each game is predicted only from the results that came before it.'),
    long: T(`Ξαναπαίζουμε τη σεζόν σαν να μην ξέραμε το μέλλον: μετά τους πρώτους ${M.warmup} αγώνες, πριν από κάθε αγωνιστική το μοντέλο ξέρει μόνο όσα είχαν γίνει ως τότε και προβλέπει τα επόμενα παιχνίδια.`,
      `We replay the season as if we didn't know the future: after the first ${M.warmup} games, before every round the model knows only what had happened so far and predicts the next games.`),
    good: T('Έτσι βγήκαν οι προβλέψεις της προηγούμενης σεζόν που βλέπετε στα αποτελέσματα.', 'This is how the previous season\'s predictions in the results were made.'),
    now: () => T(`${M.n_test} αγώνες`, `${M.n_test} games`),
  },
  form: {
    icon: '📊', title: T('Φόρμα (L5)', 'Form (L5)'),
    short: T('Μέση διαφορά πόντων στους 5 τελευταίους αγώνες.', 'Average point margin over the last 5 games.'),
    long: T('Δείχνει ποιος «ανεβαίνει» και ποιος «πέφτει» πέρα από το Elo. Χρειάζονται τουλάχιστον 3 αγώνες της σεζόν για να μετρήσει, γι\' αυτό στις πρώτες αγωνιστικές το μοντέλο στηρίζεται περισσότερο στο Elo.',
      'It shows who is rising and who is slipping, beyond Elo. It needs at least 3 games of the season to count, so in the first rounds the model leans more on Elo.'),
    good: T('Στη βαθμολογία: Ν = νίκη, Η = ήττα, από τον παλαιότερο στον νεότερο αγώνα.', 'In the standings: W = win, L = loss, from oldest to most recent.'),
    now: () => T(`${M.coef[1]} π. ανά πόντο φόρμας`, `${M.coef[1]} pts per point of form`),
  },
  sim: {
    icon: '🎲', title: T('Πιθανότητες σεζόν', 'Season projections'),
    short: T('Οι αγώνες που απομένουν παίζονται χιλιάδες φορές στον υπολογιστή: πόσο συχνά παίρνει κάθε ομάδα τον τίτλο, μπαίνει στα πλέι-οφ ή πέφτει.', 'The remaining games are played out thousands of times: how often each team wins the title, makes the playoffs or goes down.'),
    long: T('Για κάθε αγώνα που απομένει, το μοντέλο δίνει μια αναμενόμενη διαφορά πόντων. Σε κάθε προσομοίωση, η διαφορά «κληρώνεται» γύρω από αυτή την τιμή, όπως ακριβώς υπολογίζεται και η πιθανότητα νίκης. Οι νίκες προστίθενται στη σημερινή βαθμολογία, η σεζόν κατατάσσεται, και αυτό επαναλαμβάνεται χιλιάδες φορές. Το ποσοστό των σεζόν όπου μια ομάδα τερματίζει πρώτη είναι η πιθανότητα τίτλου της.',
      'For every remaining game the model gives an expected point margin. In each simulation the margin is drawn around that value, exactly as the win probability is computed. Wins are added to today\'s table, the season is ranked, and this is repeated thousands of times. The share of seasons a team finishes first is its title chance.'),
    good: T('Η δύναμη των ομάδων θεωρείται σταθερή ως το τέλος, και οι ισοβαθμίες λύνονται με τη διαφορά πόντων. Νωρίς στη σεζόν, μία αγωνιστική αλλάζει πολύ τα ποσοστά.', 'Team strength is held fixed to the end, and ties are broken by point difference. Early in the season a single round moves the numbers a lot.'),
    now: () => D.projection ? T(`${D.projection.runs.toLocaleString('el-GR')} προσομοιώσεις`, `${D.projection.runs.toLocaleString('en-GB')} simulations`) : '–',
  },
};

/** All graded picks where the model gave the favourite ≥ HIT_THRESHOLD. */
function confidentPicks() {
  return played.filter(g => g.pick && favProb(g.pick) >= HIT_THRESHOLD);
}
