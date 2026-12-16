// page: help — how to use the app without ever touching a terminal.
// The desktop app gets the full manual; the public site only what visitors need.
// The desktop manual is for the site's owner and stays in Greek; the public part has both.

function cloudHelp() {
  return h('section', {class: 'panel howto'}, sectionHead('Η δημόσια έκδοση του site'),
    h('p', null, 'Υπάρχει και δημόσια έκδοση, για να βλέπετε το site από το κινητό ή να το μοιράζεστε με φίλους. Ενημερώνεται αυτόματα: κάθε μέρα ελέγχει για νέα αποτελέσματα και αγώνες και, όταν χρειάζεται, καταγράφει προβλέψεις πριν από το τζάμπολ. Ο υπολογιστής σας δεν χρειάζεται να είναι ανοιχτός.'),
    h('ul', null,
      h('li', null, h('b', null, 'Ενημέρωση τώρα:'), ' στο github.com, στο repo → Actions → «Site» → Run workflow → Run workflow.'),
      h('li', null, h('b', null, 'Μηνύματα της φόρμας:'), ' console.firebase.google.com → Firestore Database → contact_messages.'),
      h('li', null, 'Τα νέα μηνύματα της δημόσιας φόρμας προωθούνται στο γραμματοκιβώτιο του TipOff. Ο έλεγχος προγραμματίζεται ανά 15 λεπτά και ενδέχεται να καθυστερήσει. Στο GitHub → Actions → Contact mail βλέπετε την κατάσταση. Στη βάση το queuedAt σημαίνει αναμονή και το mailedAt αποδοχή από τον διακομιστή email.'),
      h('li', null, 'Όταν ολοκληρωθεί η επικοινωνία, ανοίξτε το μήνυμα στη βάση και πατήστε Add field. Βάλτε closedAt, τύπο timestamp και την ημερομηνία κλεισίματος. Για ανεπιθύμητα βάλτε μόνο spamAt με την ώρα χαρακτηρισμού. Η νυχτερινή διαδικασία διαγράφει τα πρώτα σε έξι μήνες και τα δεύτερα σε 30 ημέρες. Χωρίς πεδίο το μήνυμα μένει ανοιχτό. Αν ανοίξει ξανά, αφαιρέστε το πεδίο. Ελέγχετε και τα test_contact_messages. Διαγράφετε τα αντίγραφα email χωριστά στις ίδιες προθεσμίες.'),
      h('li', null, h('b', null, 'Αλλαγές στο site:'), ' τις βλέπετε πρώτα στο δοκιμαστικό site, πάντα στο ίδιο link: gbl-predictor-test.web.app (με κίτρινη λωρίδα). Ανεβαίνουν στο κανονικό μόνο όταν πείτε «ναι».')),
    h('p', null, 'Σε αυτή την εφαρμογή, το ', h('span', {class: 'kbd'}, '⟳ Ανανέωση'), ' φέρνει τα δεδομένα που ενημέρωσε το GitHub, ώστε εφαρμογή και site να δείχνουν ακριβώς τα ίδια.'));
}

function publicHelp() {
  return [
    pageBanner(T('Οδηγίες', 'Help'), T('Τι θα βρείτε σε κάθε σελίδα και πώς να χρησιμοποιήσετε το site.', 'How to use the site')),
    h('section', {class: 'panel howto'}, sectionHead(T('Ενημέρωση', 'Updates')),
      h('p', null, T('Κάθε μέρα ελέγχει για νέα αποτελέσματα και αγώνες. Όταν χρειάζεται, ενημερώνει τα αποτελέσματα και καταγράφει προβλέψεις πριν από το τζάμπολ.', 'The site checks daily for new results and fixtures, then records predictions for upcoming games.'))),
    siteGuide(),
  ];
}

function siteGuide() {
  return h('section', {class: 'panel howto'}, sectionHead(T('Τι θα βρείτε', 'What you\'ll find')),
    h('dl', {class: 'glossary'},
      ...[[url('home'), T('Αρχική', 'Home'), T('Η επόμενη αγωνιστική, τα μεγάλα φαβορί που κέρδισαν, η βαθμολογία και τα τελευταία αποτελέσματα.', 'The next round, the strong favourites that won, the standings and the latest results.')],
        [url('predictions'), T('Προβλέψεις', 'Predictions'), T('Καρτέλες: Επόμενη αγωνιστική, ιστορικό με φίλτρα, 🔥 επιτυχίες, όλοι οι αγώνες.', 'Tabs: next round, history with filters, 🔥 hits, all games.')],
        [url('standings'), T('Βαθμολογία', 'Standings'), T('Πλήρης πίνακας με ταξινόμηση, Elo και η εξέλιξή του. Καρτέλα «Πιθανότητες σεζόν»: τίτλος, πλέι-οφ και υποβιβασμός από χιλιάδες προσομοιώσεις.', 'The full sortable table, Elo and how it has moved. The "Season projections" tab: title, playoff and relegation chances from thousands of simulations.')],
        [url('teams'), T('Ομάδες', 'Teams'), T('Σελίδα για κάθε ομάδα: επισκόπηση, αποτελέσματα, πρόγραμμα.', 'A page for every team: overview, results, schedule.')],
        [url('schedule'), T('Πρόγραμμα', 'Schedule'), T('Όλοι οι αγώνες ανά μήνα ή ανά ομάδα.', 'Every game by month or by team.')],
        [url('model'), T('Μοντέλο', 'Model'), T('Απόδοση, ο οδηγός με όλους τους δείκτες, και πώς δουλεύει.', 'Performance, the guide to every metric, and how it works.')],
      ].flatMap(([href, title, text]) => [h('dt', null, h('a', {class: 'tlink', href}, h('span', {class: 'tname'}, title))), h('dd', null, text)]),
      h('dt', null, 'EN / ΕΛ'), h('dd', null, T('Το κουμπί πάνω δεξιά (στο κινητό: Μενού → English) ανοίγει την ίδια σελίδα στα αγγλικά.', 'The button at the top right (on phones: Menu → Ελληνικά) opens the same page in Greek.')),
      h('dt', null, T('Η ομάδα σας', 'Your team')), h('dd', null, T('Το μενού πάνω δεξιά τονίζει την ομάδα σας παντού. Το ◐ αλλάζει ανάμεσα σε σκοτεινό και φωτεινό θέμα.', 'The menu at the top right highlights your team everywhere. ◐ switches between the dark and light themes.')),
    ));
}

pages.help = () => PUBLIC ? publicHelp() : [
  pageBanner('Οδηγίες', 'Όλα γίνονται με κλικ, χωρίς εντολές.'),
  h('section', {class: 'panel howto'}, sectionHead('Άνοιγμα και χρήση της εφαρμογής'),
    h('ol', {class: 'steps'},
      h('li', null, h('b', null, `Κάντε διπλό κλικ στο εικονίδιο «${BRAND.name}»`), ' στην επιφάνεια εργασίας. Θα ανοίξει ένα παράθυρο και, λίγα δευτερόλεπτα αργότερα, η εφαρμογή. Αν έχουν περάσει πάνω από 6 ώρες, θα ελέγξει πρώτα για νέα αποτελέσματα (~20 δευτερόλεπτα). Δεν χρειάζεται να ανοίξετε το VS Code.'),
      h('li', null, h('b', null, 'Αφήστε ανοιχτό το παράθυρο της εφαρμογής'), ' όσο τη χρησιμοποιείτε. Χρειάζεται για να λειτουργούν τα κουμπιά «Ανανέωση» και «Αποστολή».'),
      h('li', null, 'Πατήστε ', h('span', {class: 'kbd'}, '⟳ Ανανέωση'), ' πάνω δεξιά για να δείτε τα πιο πρόσφατα δεδομένα. Η εφαρμογή ενημερώνει αποτελέσματα και πρόγραμμα, εκπαιδεύει ξανά το μοντέλο και καταγράφει τις προβλέψεις της επόμενης αγωνιστικής.'),
      h('li', null, h('b', null, 'Όταν τελειώσετε:'), ' κλείστε τη σελίδα και το παράθυρο.'))),
  SITE.cloud_sync ? null : h('section', {class: 'panel howto'}, sectionHead('Πότε χρειάζεται ανανέωση'),
    h('p', null, h('b', null, 'Μετά από κάθε αγωνιστική και πριν από τον πρώτο αγώνα της επόμενης.'), ' Έτσι οι προβλέψεις καταγράφονται πριν αρχίσουν οι αγώνες και το ιστορικό παραμένει αξιόπιστο.'),
    h('p', null, 'Η υπηρεσία δεδομένων έχει όριο 500 αιτημάτων τον μήνα, και κάθε ανανέωση χρησιμοποιεί περίπου 6–8.')),
  siteGuide(),
  SITE.cloud_sync ? cloudHelp() : null,
  h('section', {class: 'panel howto'}, sectionHead('Αν κάτι δεν πάει καλά'),
    h('dl', {class: 'glossary'},
      h('dt', null, '«API rejected the key»'), h('dd', null, 'Το κλειδί ή η συνδρομή στο RapidAPI έληξε. Κάντε ξανά Subscribe στο FlashScore (δωρεάν πλάνο) και ζητήστε από το Claude να προσθέσει το νέο κλειδί.'),
      h('dt', null, '«rate limit»'), h('dd', null, 'Τελείωσαν οι κλήσεις του μήνα. Η σελίδα δείχνει κανονικά τα τελευταία δεδομένα.'),
      h('dt', null, '«Unmapped team names»'), h('dd', null, 'Το API έφερε όνομα ομάδας που δεν αναγνωρίζεται, συνήθως νέας ομάδας. Ζητήστε από το Claude να το προσθέσει.'),
      h('dt', null, 'Τα κουμπιά δεν κάνουν τίποτα'), h('dd', null, `Η σελίδα άνοιξε απευθείας από αρχείο και όχι από το εικονίδιο. Ανοίξτε την από το «${BRAND.name}».`),
      h('dt', null, 'Δεν ανοίγει η εφαρμογή'), h('dd', null, 'Δείτε τι μήνυμα εμφανίζεται στο παράθυρο και στείλτε το στο Claude.'))),
];
