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
    h('h2', {id:'privacy-title'}, T('Να μετρήσουμε την επίσκεψή σας;','May we count your visit?')),
    h('p', null, T('Έτσι βλέπουμε ποιες σελίδες έχουν τη μεγαλύτερη κίνηση και ποιες αργούν να ανοίξουν. Μπορείτε να αλλάξετε γνώμη ανά πάσα στιγμή. ',
      'This helps us see which pages are popular and which load slowly. You can change your mind at any time. '),
      h('a', {href:url('privacy'), onclick:() => { privacyBox.hidden = true; }}, T('Πολιτική Απορρήτου','Privacy Policy'))),
    h('div', null, button('no', T('Όχι','No')), button('yes', T('Ναι','Yes'))));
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

function legalParagraph(el, en) {
  return h('p', null, T(el, en));
}

function legalSection(el, en, ...paragraphs) {
  return h('section', null, h('h2', null, T(el, en)), ...paragraphs);
}
const legalDate = T('Τελευταία ενημέρωση 16 Δεκεμβρίου 2026','Last updated 16 December 2026');
const contactLink = () => h('a', {href:url('contact')}, T('φόρμα επικοινωνίας','contact form'));
const privacyEmail = () => D.contact_email
  ? h('a', {href:'mailto:' + D.contact_email}, D.contact_email)
  : contactLink();

pages.privacy = () => [
  pageBanner(T('Πολιτική Απορρήτου','Privacy Policy'), legalDate),
  h('article', {class:'panel legal'},
    legalSection('Όταν μπαίνετε στο TipOff', 'When you visit TipOff',
      legalParagraph('Μπορείτε να δείτε τις προβλέψεις, τα αποτελέσματα και τη βαθμολογία χωρίς να ανοίξετε λογαριασμό ή να μας δώσετε το email σας.',
        'You can check predictions, scores and standings without creating an account or giving us your email address.'),
      legalParagraph('Η Google φιλοξενεί το TipOff μέσω του Firebase Hosting. Για να εντοπίζει τυχόν κατάχρηση και να μετρά τη χρήση της υπηρεσίας, κρατά τη διεύθυνση IP της σύνδεσής σας για μερικούς μήνες.',
        'Google hosts TipOff through Firebase Hosting. It keeps your IP address for a few months to detect abuse and measure service usage.')),
    legalSection('Τι μαθαίνουμε από τις επισκέψεις', 'What visits tell us',
      legalParagraph('Πόσοι διαβάζουν την ανάλυση ενός αγώνα; Αργεί να ανοίξει η βαθμολογία στο κινητό; Τα στατιστικά μάς βοηθούν να απαντάμε σε τέτοιες ερωτήσεις. Εσείς επιλέγετε αν θα μετρήσουμε την επίσκεψή σας. Ό,τι κι αν επιλέξετε, έχετε πρόσβαση σε όλες τις σελίδες.',
        'How many people read a match preview? Do the standings load slowly on phones? Analytics help us answer questions like these. You decide whether we count your visit. Every page is available either way.'),
      h('p', null, T('Αν συμφωνήσετε, το ', 'If you agree, '),
        h('a', {href:'https://developers.cloudflare.com/web-analytics/data-metrics/core-web-vitals/'}, 'Cloudflare Web Analytics'),
        T(' καταγράφει ποια σελίδα ανοίξατε, πόσο γρήγορα φόρτωσε, τη χώρα, το πρόγραμμα περιήγησης και το λειτουργικό σύστημα. Για αυτές τις μετρήσεις δεν χρησιμοποιεί cookies. Μπορούμε να δούμε τα στατιστικά των τελευταίων έξι μηνών.',
          ' records the page you opened, its loading speed, your country, browser and operating system. It uses no cookies for these measurements. We can view the last six months of statistics.')),
      legalParagraph('Η συσκευή σας θυμάται την επιλογή σας για 180 ημέρες. Μπορείτε να αλλάξετε γνώμη οποιαδήποτε στιγμή από τις «Ρυθμίσεις απορρήτου». Αν ανακαλέσετε τη συγκατάθεσή σας, σταματάμε τις νέες μετρήσεις. Η ανάκληση δεν επηρεάζει τη νομιμότητα των προηγούμενων μετρήσεων.',
        'Your device remembers your choice for 180 days. You can change it at any time in Privacy settings. Withdrawing consent stops new measurements and does not affect the lawfulness of earlier ones.'),
      PUBLIC && privacyButton()),
    legalSection('Τι θυμάται η συσκευή σας', 'What your device remembers',
      legalParagraph('Για να βρίσκετε το TipOff όπως το αφήσατε, το πρόγραμμα περιήγησης αποθηκεύει την ομάδα που επιλέξατε, το θέμα εμφάνισης και πόσες γραμμές θέλετε να βλέπετε στους πίνακες. Κρατά επίσης αντίγραφα δημόσιων σελίδων για να τις διαβάζετε χωρίς σύνδεση. Μπορείτε να τα αφαιρέσετε αν διαγράψετε τα δεδομένα του TipOff από το πρόγραμμα περιήγησης.',
        'Your browser saves your team, colour theme and preferred number of table rows. It also keeps copies of public pages for offline reading. You can remove these by clearing TipOff site data in your browser.'),
      legalParagraph('Αφού στείλετε μήνυμα, ένα cookie με το όνομα tipoff-last-message κρατά την ώρα αποστολής για ένα λεπτό. Έτσι περιορίζουμε τις επαναλαμβανόμενες αποστολές.',
        'After you send a message, a cookie called tipoff-last-message remembers the time for one minute to limit repeat submissions.')),
    legalSection('Όταν μας γράφετε', 'When you write to us',
      legalParagraph('Στη φόρμα ζητάμε το μήνυμά σας και ένα email για να σας απαντήσουμε. Αυτά τα δύο πεδία είναι απαραίτητα. Το όνομά σας είναι προαιρετικό. Μαζί με το μήνυμα κρατάμε το θέμα και την ώρα αποστολής. Δεν χρησιμοποιούμε το email σας για διαφημίσεις.',
        'The form requires your message and an email address so we can reply. Your name is optional. We also save the topic and the time you sent the message. We never use your email for advertising.'),
      legalParagraph('Το μήνυμά σας αποθηκεύεται στο Cloud Firestore της Google στην Ευρωπαϊκή Ένωση. Το GitHub Actions στέλνει ένα αντίγραφο στο email του TipOff μέσω της Papaki. Πρόσβαση έχουν μόνο όσοι διαχειρίζονται την επικοινωνία του TipOff και οι πάροχοι που τη διευκολύνουν, στον βαθμό που χρειάζεται.',
        'Google stores your message in Cloud Firestore in the EU. GitHub Actions sends a copy to the TipOff inbox through Papaki. Access is limited to the people who handle TipOff correspondence and the providers who need it to deliver these services.')),
    legalSection('Πότε διαγράφουμε τα μηνύματα', 'When we delete messages',
      legalParagraph('Κρατάμε την αλληλογραφία μας όσο ασχολούμαστε με το θέμα σας και για έξι μήνες μετά, σε περίπτωση που χρειαστεί να επανέλθουμε. Αυτό ισχύει και για τα αντίγραφα στο email. Αν χαρακτηρίσουμε ένα μήνυμα ανεπιθύμητο, το διαγράφουμε μέσα σε 30 ημέρες. Κρατάμε στοιχεία για περισσότερο χρόνο μόνο αν το απαιτεί ο νόμος.',
        'We keep our correspondence while we work on your request and for six months afterwards in case we need to follow up. This includes email copies. We delete messages within 30 days of marking them as spam. We only keep information longer if the law requires it.')),
    legalSection('Σε ποια νομική βάση στηριζόμαστε', 'Our legal basis',
      legalParagraph('Για να λειτουργεί το TipOff με ασφάλεια, να περιορίζουμε την κατάχρηση και να απαντάμε στα μηνύματά σας, στηριζόμαστε στο έννομο συμφέρον μας. Για τα προαιρετικά στατιστικά ζητάμε τη συγκατάθεσή σας. Όταν ασκείτε τα δικαιώματά σας, έχουμε νομική υποχρέωση να εξετάσουμε το αίτημά σας (άρθρο 6 παρ. 1 στ΄, α΄ και γ΄ του ΓΚΠΔ αντίστοιχα).',
        'We rely on our legitimate interests to run TipOff securely, prevent abuse and reply to messages. We ask for consent for optional analytics. We have a legal obligation to handle requests about your rights (GDPR Article 6(1)(f), (a) and (c) respectively).')),
    legalSection('Πού γίνεται η επεξεργασία', 'Where processing takes place',
      legalParagraph('Ορισμένοι πάροχοι μπορεί να επεξεργάζονται δεδομένα και εκτός του Ευρωπαϊκού Οικονομικού Χώρου, μεταξύ άλλων στις ΗΠΑ. Ανάλογα με τη χώρα και την υπηρεσία, οι όροι τους προβλέπουν αποφάσεις επάρκειας ή τυποποιημένες συμβατικές ρήτρες της Ευρωπαϊκής Επιτροπής. Μπορείτε να μας ζητήσετε αντίγραφο των σχετικών εγγυήσεων.',
        'Some providers may process data outside the European Economic Area, including in the US. Depending on the country and service, their terms refer to adequacy decisions or European Commission standard contractual clauses. You can ask us for a copy of the relevant safeguards.'),
      h('p', null, T('Περισσότερες πληροφορίες από τους παρόχους μας', 'More from our providers'), ' · ',
        h('a', {href:'https://firebase.google.com/support/privacy'}, 'Firebase'), ' · ',
        h('a', {href:'https://cloud.google.com/terms/data-processing-addendum/'}, 'Google Cloud'), ' · ',
        h('a', {href:'https://www.cloudflare.com/cloudflare-customer-dpa/'}, 'Cloudflare'), ' · ',
        h('a', {href:'https://docs.github.com/en/site-policy/privacy-policies/github-general-privacy-statement'}, 'GitHub'))),
    legalSection('Πώς μπορείτε να ασκήσετε τα δικαιώματά σας', 'How to exercise your rights',
      h('p', null, D.privacy_controller && T(`Υπεύθυνος για την επεξεργασία των δεδομένων σας στο TipOff είναι ο ${D.privacy_controller}. `, `${D.privacy_controller} is the data controller for TipOff. `),
        T('Για οποιαδήποτε ερώτηση ή αίτημα, γράψτε μας εδώ', 'For questions or requests, contact us here'), ' · ', privacyEmail(), '. ',
        T('Συνήθως απαντάμε μέσα σε έναν μήνα.', 'We normally reply within one month.')),
      legalParagraph('Μπορείτε να μάθετε ποια στοιχεία σας κρατάμε, να πάρετε αντίγραφο και να ζητήσετε να διορθώσουμε τυχόν λάθη. Όπου το προβλέπει ο νόμος, μπορείτε επίσης να ζητήσετε διαγραφή, περιορισμό της χρήσης ή μεταφορά των δεδομένων σας.',
        'You can ask what information we hold about you, get a copy and have mistakes corrected. Where applicable, you can also ask us to delete your data, restrict its use or transfer it.'),
      h('p', null, h('strong', null, T('Δικαίωμα εναντίωσης. ', 'Right to object. ')),
        T('Όταν βασιζόμαστε στο έννομο συμφέρον μας, μπορείτε να αντιταχθείτε στη χρήση των στοιχείων σας για λόγους που αφορούν τη δική σας περίπτωση.',
          'When we rely on our legitimate interests, you may object to our use of your data on grounds relating to your circumstances.')),
      h('p', null, T('Έχετε επίσης το δικαίωμα να υποβάλετε καταγγελία στην ', 'You also have the right to lodge a complaint with the '),
        h('a', {href:'https://www.dpa.gr/'}, T('Αρχή Προστασίας Δεδομένων Προσωπικού Χαρακτήρα','Hellenic Data Protection Authority')), '.')))
];

pages.terms = () => [
  pageBanner(T('Όροι Χρήσης','Terms of Use'), legalDate),
  h('article', {class:'panel legal'},
    legalSection('Πώς να διαβάζετε τις προβλέψεις', 'Reading our predictions',
      legalParagraph('Όταν δίνουμε σε μια ομάδα 70% πιθανότητα νίκης, υπάρχει ακόμα 30% πιθανότητα να χάσει. Οι προβλέψεις του TipOff είναι στατιστικές εκτιμήσεις και δεν αποτελούν συμβουλές για στοίχημα.',
        'When we give a team a 70% chance of winning, there is still a 30% chance it will lose. TipOff predictions are statistical estimates and do not constitute betting advice.')),
    legalSection('Πρόγραμμα και αποτελέσματα', 'Fixtures and results',
      legalParagraph('Οι ώρες των αγώνων μπορεί να αλλάξουν και κάποιες ενημερώσεις να εμφανιστούν με καθυστέρηση. Αν σκοπεύετε να πάτε στο γήπεδο, ελέγξτε πρώτα το επίσημο πρόγραμμα.',
        'Tip-off times can change and updates may take time to appear. If you plan to attend a game, check the official schedule before you leave.'),
      h('p', null, T('Είδατε λάθος σε κάποιο σκορ ή στην ώρα ενός αγώνα; Γράψτε μας στη ', 'Spotted a mistake in a score or tip-off time? Let us know through our '), contactLink(), '.')),
    legalSection('Όταν μοιράζεστε μια πρόβλεψη', 'Sharing a prediction',
      legalParagraph('Μπορείτε να μοιράζεστε συνδέσμους και κάρτες αγώνων αναφέροντας το TipOff ως πηγή. Τα σήματα και τα λογότυπα ανήκουν στους δικαιούχους τους. Για το λογισμικό ισχύουν οι αντίστοιχες άδειες χρήσης. Αν ανοίξετε μια άλλη εφαρμογή για να μοιραστείτε κάτι, εκεί ισχύει η δική της πολιτική απορρήτου.',
        'You can share links and match cards with credit to TipOff. Trademarks and logos belong to their owners. Software is subject to its respective licences. If you open another app to share something, its privacy policy applies there.')),
    legalSection('Χρήση της ιστοσελίδας', 'Using the site',
      legalParagraph('Δεν επιτρέπονται η αποστολή ανεπιθύμητων μηνυμάτων, οι προσπάθειες πρόσβασης χωρίς άδεια ή η παρεμπόδιση της λειτουργίας του TipOff. Οι όροι αυτοί δεν περιορίζουν τα δικαιώματα που σας εξασφαλίζει ο νόμος.',
        'Please do not send spam, attempt unauthorised access or interfere with the operation of TipOff. These terms do not limit your statutory rights.')))
];
