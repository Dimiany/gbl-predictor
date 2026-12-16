// Optional statistics are off until a visitor chooses them. Preview never has a beacon.
const privacyKey = 'tipoff-analytics-v1';
const choiceLifetime = 180 * 86400000;
let privacyBox, beaconLoaded = false;

function privacyChoice() {
  const [answer, at] = (store.get(privacyKey) || '').split(':');
  const age = Date.now() - Number(at);
  return age >= 0 && age < choiceLifetime && ['yes', 'no'].includes(answer) ? answer : '';
}

function loadStatistics() {
  const config = document.querySelector('meta[name="tipoff-analytics"]');
  if (beaconLoaded || SITE.mode !== 'live' || !config || privacyChoice() !== 'yes') return;
  const script = document.createElement('script');
  script.dataset.cfBeacon = config.content;
  script.src = config.dataset.url;
  beaconLoaded = true;
  document.head.append(script);
}

function showPrivacy() {
  privacyBox.hidden = false;
  privacyBox.querySelector('button').focus({preventScroll:true});
}

function privacyButton() {
  return h('button', {class:'privacy-button', type:'button', onclick:showPrivacy}, T('Ρυθμίσεις απορρήτου','Privacy settings'));
}

function privacyLinks() {
  return h('nav', {class:'privacy-links', 'aria-label':T('Νομικά','Legal')},
    h('a', {href:url('privacy')}, T('Πολιτική Απορρήτου','Privacy Policy')),
    PUBLIC && privacyButton(),
    h('a', {href:url('terms')}, T('Όροι Χρήσης','Terms of Use')),
    h('a', {href:url('contact')}, T('Επικοινωνία','Contact')));
}

function initPrivacy() {
  store.remove('tipoff-last-message');
  if (!PUBLIC) return;
  const choose = value => {
    store.remove(privacyKey);
    store.set(privacyKey, value + ':' + Date.now());
    privacyBox.hidden = true;
    // Unload the running third-party script, including its SPA event listeners.
    if (beaconLoaded && value !== 'yes') location.reload();
    else loadStatistics();
  };
  const button = (value, label) => h('button', {type:'button', class:'btn', onclick:() => choose(value)}, label);
  privacyBox = h('aside', {class:'privacy-box', 'aria-labelledby':'privacy-title', hidden:!!privacyChoice()},
    h('h2', {id:'privacy-title'}, T('Στατιστικά επισκεψιμότητας','Site analytics')),
    h('p', null, T('Με την άδειά σας, το Cloudflare μετρά τις επισκέψεις και την ταχύτητα των σελίδων. Μπορείτε να αλλάξετε επιλογή στο κάτω μέρος κάθε σελίδας. ',
      'With your permission, Cloudflare measures visits and page speed. You can change your choice in the footer. '),
      h('a', {href:url('privacy'), onclick:() => { privacyBox.hidden = true; }}, T('Πολιτική Απορρήτου','Privacy Policy'))),
    h('div', null, button('no', T('Απόρριψη','Reject')), button('yes', T('Αποδοχή','Accept'))));
  document.querySelector('.viz-root').append(privacyBox);
  function refreshChoice() {
    if (beaconLoaded && privacyChoice() !== 'yes') location.reload();
    else {
      privacyBox.hidden = !!privacyChoice();
      loadStatistics();
    }
  }
  setInterval(() => {
    if (beaconLoaded && privacyChoice() !== 'yes') refreshChoice();
  }, 60000);
  addEventListener('storage', e => { if (!e.key || e.key === privacyKey) refreshChoice(); });
  addEventListener('pageshow', e => { if (e.persisted) refreshChoice(); });
  document.addEventListener('visibilitychange', () => {
    if (!document.hidden && beaconLoaded && privacyChoice() !== 'yes') refreshChoice();
  });
  loadStatistics();
}

function legalSection(title, ...content) {
  return h('section', null, h('h2', null, title), h('p', null, ...content));
}
const legalDate = T('Τελευταία ενημέρωση 16 Δεκεμβρίου 2026','Last updated 16 December 2026');
const contactLink = () => h('a', {href:url('contact')}, T('Επικοινωνία','Contact'));

pages.privacy = () => [
  pageBanner(T('Πολιτική Απορρήτου','Privacy Policy'), legalDate),
  h('article', {class:'panel legal'},
    legalSection(T('Ποιος διαχειρίζεται τα στοιχεία σας','Who handles your data'),
      T('Η πολιτική αφορά τον δημόσιο ιστότοπο TipOff. Για θέματα προσωπικών δεδομένων χρησιμοποιήστε τη φόρμα ', 'This policy covers the public TipOff website. For privacy requests use '), contactLink(), '. ',
      D.privacy_controller && h('strong', null, T('Υπεύθυνος επεξεργασίας', 'Data controller') + ' · ' + D.privacy_controller),
      D.contact_email && [' · ', h('a', {href:'mailto:' + D.contact_email}, D.contact_email)]),
    legalSection(T('Όταν μας γράφετε','When you contact us'),
      T('Χρειαζόμαστε το email σας για να απαντήσουμε και το μήνυμα για να εξετάσουμε το αίτημα. Χωρίς αυτά η φόρμα δεν αποστέλλεται. Καταγράφουμε επίσης το θέμα, τον χρόνο αποστολής και, αν θέλετε, το όνομά σας. Δεν στέλνουμε διαφημίσεις. Αποφύγετε ευαίσθητα στοιχεία και πληροφορίες για τρίτους.',
        'We need your email to reply and your message to handle the request. Both are required to submit the form. We also record the topic, submission time and, if you wish, your name. We do not send marketing emails. Avoid sensitive details and information about others.')),
    legalSection(T('Γιατί χρησιμοποιούμε τα δεδομένα','Why we use data'),
      T('Έχουμε έννομο συμφέρον να απαντάμε σε αιτήματα, να παρέχουμε τον ιστότοπο και να αποτρέπουμε κατάχρηση (άρθρο 6 παρ. 1 στ΄ ΓΚΠΔ). Για αιτήματα άσκησης δικαιωμάτων τηρούμε τις νομικές μας υποχρεώσεις (γ΄). Τα προαιρετικά στατιστικά βασίζονται στη συγκατάθεσή σας (α΄). Οι αθλητικές προβλέψεις αφορούν αγώνες και δεν λαμβάνουμε αυτοματοποιημένες αποφάσεις για εσάς.',
        'Our legitimate interests are answering requests, delivering the site and preventing abuse (GDPR Article 6(1)(f)). We handle rights requests to meet legal obligations (c). Optional analytics rely on your consent (a). Our predictions concern games. We do not make automated decisions about you.')),
    legalSection(T('Πρόσβαση και χρόνος διατήρησης','Access and retention'),
      T('Πρόσβαση στα μηνύματα έχουν οι εξουσιοδοτημένοι διαχειριστές και οι πάροχοι που υποστηρίζουν την υπηρεσία. Διατηρούμε τα μηνύματα και τις απαντήσεις email όσο το αίτημα είναι ανοιχτό και για έξι μήνες μετά το κλείσιμο. Διαγράφουμε τα ανεπιθύμητα εντός 30 ημερών από τον χαρακτηρισμό τους. Εξαιρούνται στοιχεία που ο νόμος απαιτεί να κρατήσουμε για περισσότερο.',
        'Authorised administrators and service providers supporting the site can access messages. We keep messages and email replies while a request is open and for six months after closure. We delete spam within 30 days of classification, subject to any legal duty to retain information longer.')),
    legalSection(T('Φιλοξενία και διαβιβάσεις','Hosting and transfers'),
      T('Η Google φιλοξενεί το TipOff μέσω Firebase Hosting και διατηρεί διευθύνσεις IP για μερικούς μήνες για ασφάλεια και ανάλυση χρήσης. Τα μηνύματα αποθηκεύονται στο Cloud Firestore στην ΕΕ. Το GitHub Actions προωθεί τα νέα μηνύματα της δημόσιας φόρμας στο γραμματοκιβώτιο του TipOff μέσω Papaki. Τα αντίγραφα email ακολουθούν τις ίδιες προθεσμίες διαγραφής. Οι πάροχοι ενδέχεται να επεξεργάζονται δεδομένα εκτός του Ευρωπαϊκού Οικονομικού Χώρου, μεταξύ άλλων στις ΗΠΑ. Οι όροι των παρόχων προβλέπουν, ανάλογα με τη διαβίβαση, αποφάσεις επάρκειας ή τυποποιημένες συμβατικές ρήτρες της Ευρωπαϊκής Επιτροπής. Για πληροφορίες ή αντίγραφο των σχετικών εγγυήσεων, επικοινωνήστε μαζί μας. ',
        'Google hosts TipOff via Firebase Hosting and retains IP addresses for several months for security and usage analysis. Messages are stored in Cloud Firestore in the EU. GitHub Actions forwards new live submissions to the TipOff mailbox via Papaki. Email copies follow the same retention schedule. Providers may process data outside the European Economic Area, including in the US. Their terms describe reliance on adequacy decisions or European Commission standard contractual clauses, depending on the transfer. Contact us for details or a copy of the relevant safeguards. '),
      h('a', {href:'https://firebase.google.com/support/privacy'}, 'Firebase Privacy'), ' · ',
      h('a', {href:'https://cloud.google.com/terms/data-processing-addendum/'}, 'Google Cloud DPA'), ' · ',
      h('a', {href:'https://www.cloudflare.com/cloudflare-customer-dpa/'}, 'Cloudflare DPA'), ' · ',
      h('a', {href:'https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement'}, 'GitHub Privacy')),
    legalSection(T('Cookies και αποθήκευση στη συσκευή','Cookies and device storage'),
      T('Μετά την αποστολή, ένα απαραίτητο cookie (tipoff-last-message) κρατά την ώρα για ένα λεπτό ώστε να περιορίζουμε επαναλαμβανόμενα μηνύματα. Ο φυλλομετρητής θυμάται τις επιλογές σας για εμφάνιση, ομάδα και μέγεθος πίνακα και κρατά τοπικά αντίγραφα δημόσιων σελίδων για χρήση χωρίς σύνδεση. Μπορείτε να τα αφαιρέσετε με διαγραφή των δεδομένων του ιστοτόπου.',
        'After submission an essential cookie (tipoff-last-message) stores the time for one minute to limit repeat submissions. Your browser remembers your theme, team and table size choices and caches public pages for offline use. Clear site data to remove them.')),
    legalSection(T('Προαιρετικά στατιστικά','Optional analytics'),
      T('Μόνο αν συμφωνήσετε, το Cloudflare Web Analytics λαμβάνει στοιχεία για τη σελίδα, την απόδοση, τον φυλλομετρητή, το λειτουργικό σύστημα και τη χώρα, χωρίς cookies ανάλυσης. Έχουμε πρόσβαση σε στατιστικά έξι μηνών. Η επιλογή σας ισχύει για 180 ημέρες και ανανεώνεται όταν επιλέξετε ξανά. Η άρνηση δεν περιορίζει τη χρήση. Μπορείτε να ανακαλέσετε τη συγκατάθεση για το μέλλον ανά πάσα στιγμή. ',
        'Only if you agree, Cloudflare Web Analytics receives page, performance, browser, operating system and country information without analytics cookies. We can access six months of statistics. Your choice on this device is valid for 180 days or until you choose again. Refusing has no effect on access. You can withdraw consent at any time for future processing. '),
      h('a', {href:'https://developers.cloudflare.com/web-analytics/data-metrics/core-web-vitals/'}, 'Cloudflare Web Analytics')),
    PUBLIC && privacyButton(),
    legalSection(T('Τα δικαιώματά σας','Your rights'),
      T('Μπορείτε να ζητήσετε πρόσβαση, αντίγραφο, διόρθωση, διαγραφή, περιορισμό ή φορητότητα, όπου εφαρμόζεται. Απαντάμε κατά κανόνα εντός ενός μήνα. Η ανάκληση δεν επηρεάζει τη νομιμότητα της προηγούμενης επεξεργασίας. ',
        'You can request access, a copy, correction, erasure, restriction or portability where applicable. We normally respond within one month. Withdrawal does not affect the lawfulness of earlier processing. '),
      h('strong', null, T('Μπορείτε να εναντιωθείτε στην επεξεργασία βάσει έννομου συμφέροντος για λόγους που αφορούν την κατάστασή σας. ', 'You may object to processing based on legitimate interests for reasons relating to your situation. ')),
      contactLink(), ' · ', h('a', {href:'https://www.dpa.gr/'}, T('Καταγγελία στην Αρχή Προστασίας Δεδομένων','Complain to the Hellenic Data Protection Authority'))))
];

pages.terms = () => [
  pageBanner(T('Όροι Χρήσης','Terms of Use'), legalDate),
  h('article', {class:'panel legal'},
    legalSection(T('Προβλέψεις και αποτελέσματα','Predictions and results'),
      T('Το TipOff παρέχει στατιστικές εκτιμήσεις για ενημέρωση. Οι πιθανότητες δεν εγγυώνται αποτέλεσμα και δεν αποτελούν στοιχηματικές συμβουλές. Δεδομένα και ώρες αγώνων ενδέχεται να αλλάξουν ή να περιέχουν λάθη. Ελέγχετε το επίσημο πρόγραμμα πριν οργανώσετε την παρουσία σας στο γήπεδο.',
        'TipOff provides statistical estimates for information. Probabilities do not guarantee results and are not betting advice. Data and tip-off times can change or contain errors. Check the official schedule before travelling.')),
    legalSection(T('Κοινοποίηση και δικαιώματα','Sharing and rights'),
      T('Μπορείτε να μοιράζεστε συνδέσμους και κάρτες αγώνων με αναφορά στο TipOff. Τα σήματα και τα λογότυπα ανήκουν στους δικαιούχους τους. Σεβαστείτε τα δικαιώματα των δημιουργών και τις άδειες του λογισμικού. Όταν ανοίγετε εξωτερική υπηρεσία κοινοποίησης, ισχύει η δική της πολιτική απορρήτου.',
        'You may share links and match cards with credit to TipOff. Trademarks and logos belong to their owners. Respect creators’ rights and software licences. External sharing services have their own privacy policies.')),
    legalSection(T('Υπεύθυνη χρήση','Responsible use'),
      T('Μην επιχειρείτε να διακόψετε τη λειτουργία της υπηρεσίας, να αποκτήσετε μη εξουσιοδοτημένη πρόσβαση ή να στείλετε ανεπιθύμητα μηνύματα. Οι όροι δεν περιορίζουν δικαιώματα που σας παρέχει υποχρεωτικά ο νόμος. Για διορθώσεις ή ερωτήσεις επιλέξτε ',
        'Do not disrupt the service, seek unauthorised access or send spam. These terms do not limit your mandatory legal rights. For corrections or questions visit '), contactLink(), '.'))
];
