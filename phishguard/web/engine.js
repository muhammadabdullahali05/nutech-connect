/* PhishGuard - browser scoring engine.
   A faithful port of phishguard/heuristics.py + reputation.py so the UI keeps
   working when the Python API is not running. Same rule ids, same weights,
   same wording, so a finding shown here matches the CLI exactly.           */

const SUSPICIOUS_TLDS = new Set(["tk","ml","ga","cf","gq","xyz","top","work","click","link","country","stream","download","racing","win","bid","loan","men","date","faith","review","party","science","cricket","accountant","kim","zip","mov","rest","cam","buzz","cyou","sbs","icu","quest","monster","fit","surf","autos","beauty","hair","mom","lol","online","site","shop","store","fun","space","website","host","press","pw","cc","ws","su","info","biz"]);

const RISKY_HOSTING = ["000webhostapp.com","weebly.com","wixsite.com","blogspot.com","github.io","firebaseapp.com","web.app","repl.co","glitch.me","herokuapp.com","netlify.app","vercel.app","pages.dev","r2.dev","ngrok.io","ngrok-free.app","trycloudflare.com","serveo.net","duckdns.org","no-ip.org","freedynamicdns.net","myftp.org","hopto.org","zapto.org"];

const SHORTENERS = new Set(["bit.ly","tinyurl.com","goo.gl","t.co","ow.ly","is.gd","buff.ly","adf.ly","bit.do","cutt.ly","rb.gy","shorturl.at","rebrand.ly","tiny.cc","lnkd.in","db.tt","qr.ae","clck.ru","soo.gd","bc.vc","urlz.fr","v.gd","x.co","short.io","t.ly"]);

const SENSITIVE_WORDS = ["login","signin","sign-in","logon","verify","verification","secure","security","account","accounts","update","confirm","confirmation","password","passwd","credential","authenticate","auth","validate","unlock","suspended","limited","restricted","recover","recovery","billing","invoice","payment","wallet","refund","bonus","prize","winner","claim","gift","free","offer","alert","warning","urgent","expire","expired","support","helpdesk","webscr","bank","banking","transfer","transaction","otp","2fa","token","ebayisapi","dispatch","appeal"];

const TARGET_BRANDS = ["paypal","apple","icloud","microsoft","office365","outlook","google","gmail","youtube","facebook","instagram","whatsapp","meta","amazon","netflix","spotify","linkedin","twitter","dropbox","adobe","steam","roblox","discord","telegram","tiktok","snapchat","binance","coinbase","blockchain","metamask","chase","wellsfargo","citibank","hsbc","barclays","santander","dhl","fedex","usps","royalmail","nadra","jazzcash","easypaisa","meezanbank","alliedbank","bankalfalah","nayapay","sadapay","telenor","daraz","alibaba","aliexpress","walmart","booking","airbnb","careem","steamcommunity","steampowered","microsoftonline","appleid","googledrive","onedrive","sharepoint","bankofamerica","americanexpress","westernunion","moneygram","trustwallet","kraken","revolut","natwest","lloydsbank"];

const RISKY_EXT = new Set(["exe","scr","bat","cmd","pif","vbs","jar","apk","msi","dll","zip","rar","7z","iso","hta","ps1","lnk"]);
const REDIRECT_KEYS = new Set(["url","redirect","redirect_uri","redirect_url","next","continue","return","returnurl","goto","dest","destination","target","link","out","forward"]);
const MULTI_SUFFIX = new Set(["co.uk","org.uk","ac.uk","gov.uk","com.au","net.au","org.au","co.nz","com.br","com.cn","com.hk","com.sg","com.tr","co.in","ac.in","gov.in","com.pk","net.pk","org.pk","edu.pk","gov.pk","co.za","co.jp","co.kr","co.id","com.my","com.ph","com.vn","com.sa","com.eg","co.ke","com.bd","com.np","com.mx"]);

const KNOWN_GOOD = new Set(["google.com","google.com.pk","youtube.com","gmail.com","facebook.com","instagram.com","whatsapp.com","meta.com","twitter.com","x.com","linkedin.com","reddit.com","pinterest.com","tiktok.com","quora.com","medium.com","wikipedia.org","archive.org","microsoft.com","microsoftonline.com","office.com","live.com","outlook.com","bing.com","sharepoint.com","apple.com","icloud.com","amazon.com","amazonaws.com","cloudflare.com","digitalocean.com","oracle.com","ibm.com","salesforce.com","adobe.com","atlassian.com","slack.com","zoom.us","notion.so","dropbox.com","box.com","figma.com","canva.com","github.com","gitlab.com","bitbucket.org","stackoverflow.com","npmjs.com","pypi.org","python.org","nodejs.org","docker.com","kubernetes.io","mozilla.org","apache.org","ubuntu.com","jetbrains.com","huggingface.co","kaggle.com","anthropic.com","openai.com","paypal.com","stripe.com","visa.com","mastercard.com","wise.com","ebay.com","etsy.com","shopify.com","walmart.com","alibaba.com","daraz.pk","olx.com.pk","foodpanda.pk","hbl.com","ubldigital.com","meezanbank.com","bankalfalah.com","jazzcash.com.pk","easypaisa.com.pk","sadapay.pk","nayapay.com","statebank.org.pk","chase.com","wellsfargo.com","hsbc.com","booking.com","airbnb.com","expedia.com","uber.com","careem.com","dhl.com","fedex.com","ups.com","usps.com","netflix.com","spotify.com","twitch.tv","steampowered.com","epicgames.com","roblox.com","discord.com","telegram.org","signal.org","imdb.com","bbc.co.uk","bbc.com","cnn.com","nytimes.com","theguardian.com","reuters.com","aljazeera.com","dawn.com","geo.tv","tribune.com.pk","thenews.com.pk","nutech.edu.pk","nust.edu.pk","comsats.edu.pk","lums.edu.pk","uet.edu.pk","pieas.edu.pk","qau.edu.pk","hec.gov.pk","fbr.gov.pk","nadra.gov.pk","mit.edu","stanford.edu","harvard.edu","ox.ac.uk","cam.ac.uk","coursera.org","edx.org","khanacademy.org","udemy.com","w3schools.com","nature.com","sciencedirect.com","ieee.org","arxiv.org","nih.gov","cdc.gov","who.int","un.org","nasa.gov","britannica.com","indeed.com","upwork.com","fiverr.com","zameen.com","pakwheels.com","weather.com","cricbuzz.com","espncricinfo.com"]);

export function normaliseUrl(raw) {
  let url = (raw || "").trim().replace(/^["']|["']$/g, "");
  if (!url) return "";
  if (!/^[a-zA-Z][a-zA-Z0-9+.-]*:\/\//.test(url)) url = "http://" + url;
  return url;
}

export function splitHost(hostname) {
  const host = (hostname || "").toLowerCase().replace(/\.+$/, "");
  const parts = host.split(".").filter(Boolean);
  if (parts.length < 2) return { subdomain: "", domain: host, suffix: "", registrable: host };
  const two = parts.slice(-2).join(".");
  let suffix, core, subdomain;
  if (MULTI_SUFFIX.has(two) && parts.length >= 3) {
    suffix = two; core = parts[parts.length - 3]; subdomain = parts.slice(0, -3).join(".");
  } else {
    suffix = parts[parts.length - 1]; core = parts[parts.length - 2]; subdomain = parts.slice(0, -2).join(".");
  }
  return { subdomain, domain: core, suffix, registrable: suffix ? core + "." + suffix : core };
}

function entropy(text) {
  if (!text) return 0;
  const counts = {};
  for (const ch of text) counts[ch] = (counts[ch] || 0) + 1;
  const n = text.length;
  return -Object.values(counts).reduce((acc, c) => acc + (c / n) * Math.log2(c / n), 0);
}

function levenshtein(a, b, cap = 2) {
  if (a === b) return 0;
  if (Math.abs(a.length - b.length) > cap) return cap + 1;
  let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
  for (let i = 1; i <= a.length; i++) {
    const cur = [i];
    for (let j = 1; j <= b.length; j++) {
      cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    }
    if (Math.min(...cur) > cap) return cap + 1;
    prev = cur;
  }
  return prev[b.length];
}

export function extractFeatures(rawUrl) {
  const raw = normaliseUrl(rawUrl);
  let parsed;
  try { parsed = new URL(raw); } catch { return null; }

  const scheme = parsed.protocol.replace(":", "").toLowerCase();
  const hostname = parsed.hostname.toLowerCase();
  const path = parsed.pathname || "";
  const query = parsed.search.replace(/^\?/, "");
  const authority = raw.split("://")[1].split("/")[0];
  const hp = splitHost(hostname);
  const body = raw.slice(scheme.length + 3);
  const lowerUrl = raw.toLowerCase();
  const lowerPath = (path + "?" + query).toLowerCase();
  let decoded = raw; try { decoded = decodeURIComponent(raw); } catch {}

  const digits = (body.match(/\d/g) || []).length;
  const hostDigits = (hostname.match(/\d/g) || []).length;
  const params = new URLSearchParams(query);
  const paramKeys = [...params.keys()];
  const portText = parsed.port;
  const lastSeg = path.split("/").pop() || "";
  const ext = lastSeg.includes(".") ? lastSeg.split(".").pop().toLowerCase() : "";

  let nearestBrand = "", brandDistance = 9;
  for (const brand of TARGET_BRANDS) {
    if (brand.length < 4) continue;
    const d = levenshtein(hp.domain, brand, 2);
    if (d < brandDistance) { brandDistance = d; nearestBrand = brand; if (d === 0) break; }
  }

  const brandInSub = TARGET_BRANDS.some(b => b.length >= 5 && hp.subdomain.includes(b)) &&
    !TARGET_BRANDS.some(b => hp.domain === b);
  const brandWithHyphen = hp.domain.includes("-") &&
    TARGET_BRANDS.some(b => b.length >= 5 && hp.domain.includes(b)) &&
    !TARGET_BRANDS.includes(hp.domain);
  const isTyposquat = brandDistance > 0 && brandDistance <= 2 && nearestBrand &&
    !TARGET_BRANDS.includes(hp.domain) && hp.domain.length >= 4;

  const domainEntropy = entropy(hp.domain);
  const vowels = (hp.domain.match(/[aeiou]/g) || []).length;
  const randomLooking = hp.domain.length >= 8 && (
    domainEntropy > 3.3 || vowels / hp.domain.length < 0.18 || /[bcdfghjklmnpqrstvwxz]{5,}/.test(hp.domain)
  );

  return {
    scheme, hostname, path, query, port: portText,
    subdomain: hp.subdomain, registrable: hp.registrable, domainCore: hp.domain, tld: hp.suffix,
    url_length: raw.length,
    hostname_length: hostname.length,
    is_https: scheme === "https" ? 1 : 0,
    host_is_ip: /^(\d{1,3}\.){3}\d{1,3}$/.test(hostname) || hostname.includes(":") ? 1 : 0,
    has_port: portText ? 1 : 0,
    nonstandard_port: portText && !["80", "443"].includes(portText) ? 1 : 0,
    has_punycode: hostname.includes("xn--") ? 1 : 0,
    subdomain_count: hp.subdomain ? hp.subdomain.split(".").filter(Boolean).length : 0,
    path_depth: path.split("/").filter(Boolean).length,
    host_hyphen_count: (hostname.match(/-/g) || []).length,
    host_digit_ratio: hostDigits / Math.max(hostname.length, 1),
    digit_ratio: digits / Math.max(body.length, 1),
    suspicious_tld: SUSPICIOUS_TLDS.has(hp.suffix.split(".").pop()) ? 1 : 0,
    risky_hosting: RISKY_HOSTING.some(h => hostname === h || hostname.endsWith("." + h)) ? 1 : 0,
    is_shortener: SHORTENERS.has(hp.registrable) ? 1 : 0,
    brand_in_subdomain: brandInSub ? 1 : 0,
    brand_in_path: TARGET_BRANDS.some(b => b.length >= 5 && lowerPath.includes(b)) ? 1 : 0,
    brand_with_hyphen: brandWithHyphen ? 1 : 0,
    is_typosquat: isTyposquat ? 1 : 0,
    nearest_brand: nearestBrand,
    brand_distance: Math.min(brandDistance, 3),
    sensitive_word_count: SENSITIVE_WORDS.filter(w => lowerUrl.includes(w)).length,
    sensitive_in_host: SENSITIVE_WORDS.filter(w => hostname.includes(w)).length,
    sensitive_in_path: SENSITIVE_WORDS.filter(w => lowerPath.includes(w)).length,
    double_slash_in_path: path.includes("//") ? 1 : 0,
    at_symbol_trick: authority.includes("@") ? 1 : 0,
    hex_encoded_count: (raw.match(/%[0-9a-fA-F]{2}/g) || []).length,
    tld_in_path: /\.(com|net|org|info|biz|co|io|gov|edu|ru|cn|uk|pk)\b/i.test(path) ? 1 : 0,
    tld_in_subdomain: /\.(com|net|org|info|biz|co|io|gov|edu|ru|cn|uk|pk)\b/i.test(hp.subdomain) ? 1 : 0,
    risky_extension: RISKY_EXT.has(ext) ? 1 : 0,
    redirect_param: paramKeys.some(k => REDIRECT_KEYS.has(k.toLowerCase())) ? 1 : 0,
    embedded_url: /https?(:|%3a)\/\//i.test(decoded.slice(8)) ? 1 : 0,
    host_entropy: entropy(hostname.replace(/\./g, "")),
    domain_entropy: domainEntropy,
    random_looking_host: randomLooking ? 1 : 0,
    query_param_count: paramKeys.length,
  };
}

/* rule table - ids, weights and wording mirror heuristics.py */
const RULES = [
  { id: "at_trick", t: "'@' used to hide the real destination", s: "critical", w: 30,
    f: x => x.at_symbol_trick,
    d: () => "Everything before '@' is ignored by the browser, so the visible brand name is decoration - the host after '@' is where you actually land." },
  { id: "ip_host", t: "IP address used instead of a domain name", s: "critical", w: 28,
    f: x => x.host_is_ip,
    d: () => "Real services publish a domain name. A bare IP address in the link is a classic sign of a throw-away host." },
  { id: "brand_subdomain", t: "Brand name sits in the subdomain, not the real domain", s: "critical", w: 27,
    f: x => x.brand_in_subdomain,
    d: x => `A well-known brand appears left of the real domain. The owner here is "${x.registrable}", not the brand.` },
  { id: "punycode", t: "Punycode / non-Latin lookalike characters", s: "critical", w: 26,
    f: x => x.has_punycode,
    d: () => "An 'xn--' host can render as Cyrillic or Greek letters identical to Latin ones (a homograph attack)." },
  { id: "typosquat", t: "Domain is a near-miss of a known brand", s: "critical", w: 25,
    f: x => x.is_typosquat,
    d: x => `"${x.domainCore}" is ${x.brand_distance} character edit(s) from "${x.nearest_brand}" - typosquatting.` },
  { id: "risky_extension", t: "Link points at an executable or archive", s: "critical", w: 24,
    f: x => x.risky_extension,
    d: () => "The URL ends in a downloadable program or archive (.exe, .apk, .zip, .scr) - a common malware delivery route." },
  { id: "brand_hyphen", t: "Brand name glued to extra words with hyphens", s: "high", w: 18,
    f: x => x.brand_with_hyphen,
    d: () => "Patterns like 'paypal-secure-login.com' are registered by attackers; the brand itself does not own them." },
  { id: "suspicious_tld", t: "High-abuse top-level domain", s: "high", w: 17,
    f: x => x.suspicious_tld,
    d: x => `".${x.tld}" is free or near-free to register and is over-represented in phishing.` },
  { id: "credential_keywords", t: "Credential-harvesting keywords in the link", s: "high", w: 16,
    f: x => x.sensitive_word_count >= 3,
    d: x => `${x.sensitive_word_count} urgency / login words appear in one URL - legitimate links rarely stack these.` },
  { id: "shortener", t: "URL shortener hides the destination", s: "high", w: 15,
    f: x => x.is_shortener,
    d: () => "Shortened links cannot be judged from the text alone - expand the link before trusting it." },
  { id: "embedded_url", t: "Another URL embedded inside this one", s: "high", w: 15,
    f: x => x.embedded_url || x.redirect_param,
    d: () => "The link carries a redirect target, so a trusted-looking domain can bounce the victim to an attacker's page." },
  { id: "keywords_in_host", t: "Security wording inside the hostname", s: "high", w: 14,
    f: x => x.sensitive_in_host >= 2,
    d: () => "Words like 'secure', 'verify' or 'account' were put into the hostname to look trustworthy at a glance." },
  { id: "random_host", t: "Random-looking hostname", s: "medium", w: 13,
    f: x => x.random_looking_host,
    d: () => "The domain reads like machine-generated noise, typical of bulk-registered phishing infrastructure." },
  { id: "risky_hosting", t: "Free hosting or tunnelling service", s: "medium", w: 13,
    f: x => x.risky_hosting,
    d: () => "The page lives on free hosting / a tunnel rather than the brand's own infrastructure." },
  { id: "deep_subdomains", t: "Unusually deep subdomain chain", s: "medium", w: 12,
    f: x => x.subdomain_count >= 3,
    d: x => `${x.subdomain_count} subdomain levels are stacked to push the real domain out of view on mobile screens.` },
  { id: "nonstandard_port", t: "Non-standard port", s: "medium", w: 12,
    f: x => x.nonstandard_port && x.has_port,
    d: x => `Public websites serve on 80/443, not :${x.port}.` },
  { id: "hyphen_stuffing", t: "Hyphen stuffing in the hostname", s: "medium", w: 11,
    f: x => x.host_hyphen_count >= 3,
    d: x => `${x.host_hyphen_count} hyphens in the host - attackers chain keywords this way.` },
  { id: "tld_in_path", t: "A second domain name appears in the path", s: "medium", w: 11,
    f: x => x.tld_in_path || x.tld_in_subdomain,
    d: () => "A '.com'-style name sits in the path or subdomain to mimic the real site inside someone else's URL." },
  { id: "no_https", t: "No HTTPS", s: "medium", w: 10,
    f: x => !x.is_https,
    d: () => "Traffic is unencrypted. Any site asking for a password over plain HTTP should be treated as unsafe." },
  { id: "hex_encoding", t: "Percent-encoded characters hiding the text", s: "medium", w: 10,
    f: x => x.hex_encoded_count >= 4,
    d: () => "Heavy %-encoding is used to stop filters (and people) from reading what the link says." },
  { id: "long_url", t: "Very long URL", s: "medium", w: 9,
    f: x => x.url_length >= 90,
    d: x => `${x.url_length} characters - length is used to bury the real host behind padding.` },
  { id: "digits_in_host", t: "Digits padding the hostname", s: "low", w: 8,
    f: x => x.host_digit_ratio > 0.25 && !x.host_is_ip,
    d: () => "A high share of digits in the hostname is common in auto-generated phishing domains." },
  { id: "double_slash", t: "Double slash inside the path", s: "low", w: 7,
    f: x => x.double_slash_in_path,
    d: () => "'//' inside the path is often left over from a redirect injection." },
  { id: "clean_https_short", t: "Short, clean HTTPS link", s: "info", w: -14,
    f: x => x.is_https && x.url_length <= 60 && x.subdomain_count <= 1 &&
            x.sensitive_word_count === 0 && !x.suspicious_tld && !x.host_is_ip,
    d: () => "Encrypted, compact, no keyword stuffing and a normal domain shape - consistent with a genuine site." },
  { id: "plain_domain", t: "Plain pronounceable domain on a mainstream TLD", s: "info", w: -10,
    f: x => !x.random_looking_host && x.host_hyphen_count === 0 && x.host_digit_ratio === 0 &&
            !x.suspicious_tld && !x.brand_in_subdomain && !x.is_typosquat,
    d: () => "The domain is readable, hyphen-free and on a normal TLD." },
];

const ORDER = { critical: 0, high: 1, medium: 2, low: 3, info: 4 };

const BANDS = [
  [80, "dangerous", "Dangerous - almost certainly phishing",
   "Do not open. Do not enter any credentials. Report and delete the message."],
  [55, "suspicious", "Suspicious - several phishing traits",
   "Do not log in through this link. Reach the service by typing its address yourself."],
  [30, "caution", "Caution - some unusual traits",
   "Treat with care. Check the domain spelling before entering anything."],
  [0, "safe", "Looks safe - no strong phishing traits",
   "No strong phishing indicators found, but never enter a password on a link you did not expect."],
];

export function scanLocal(rawUrl) {
  const started = performance.now();
  const x = extractFeatures(rawUrl);
  if (!x) return { url: rawUrl, error: "That does not parse as a URL.", risk_score: 0, verdict: "safe", findings: [] };

  const findings = [];
  let risk = 0, trust = 0;
  for (const rule of RULES) {
    let hit = false;
    try { hit = Boolean(rule.f(x)); } catch { hit = false; }
    if (!hit) continue;
    findings.push({ id: rule.id, title: rule.t, severity: rule.s, weight: rule.w, detail: rule.d(x) });
    if (rule.w >= 0) risk += rule.w; else trust += -rule.w;
  }

  const net = risk - trust;
  let score = net < 0 ? Math.max(0, 6 + net * 0.25) : 100 * (1 - Math.exp(-net / 45));
  const criticals = findings.filter(f => f.severity === "critical").length;
  if (criticals >= 1) score = Math.max(score, 72);
  if (criticals >= 2) score = Math.max(score, 88);

  const allowlisted = KNOWN_GOOD.has(x.registrable);
  if (allowlisted) {
    score = Math.min(score, 12);
    findings.unshift({
      id: "allowlisted_domain", title: `Known domain: ${x.registrable}`, severity: "info", weight: -40,
      detail: "The registrable domain is on the reputation allowlist of well-known sites, so keyword-based warnings below are expected for its real login pages.",
    });
  }

  findings.sort((a, b) => ORDER[a.severity] - ORDER[b.severity] || b.weight - a.weight);
  score = Math.round(Math.max(0, Math.min(score, 99)) * 10) / 10;
  const band = BANDS.find(b => score >= b[0]);

  return {
    url: rawUrl.trim(), normalised_url: normaliseUrl(rawUrl),
    risk_score: score, verdict: band[1], verdict_label: band[2], recommended_action: band[3],
    rule_score: score, ml_probability: null, scoring_mode: "rules-only (browser)",
    model_loaded: false, findings, finding_count: findings.length,
    reputation: { registrable_domain: x.registrable, allowlisted, list_size: KNOWN_GOOD.size },
    url_parts: {
      scheme: x.scheme, hostname: x.hostname, subdomain: x.subdomain,
      registrable_domain: x.registrable, tld: x.tld, path: x.path || "/",
      query: x.query, port: x.port || (x.scheme === "https" ? "443" : "80"),
    },
    features: x,
    scan_ms: Math.round((performance.now() - started) * 1000) / 1000,
  };
}
