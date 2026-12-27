/** Sample papers for the public demo. They stay in the browser. The server does not store them. */

export const DEMO_LINE = "The demo only keeps its sample papers. A paper you add is not saved here.";
export const SCAN_LINE = "A poor scan or handwriting may need a few words added.";

const DRAWERS = [
  ["leases", "Leases"],
  ["contracts", "Contracts"],
  ["insurance", "Insurance"],
  ["taxes", "Taxes"],
  ["planfile", "Business plan"],
  ["newhire", "New hire papers"],
  ["accident", "Accident reports"],
  ["unemploy", "Unemployment claims"],
  ["handbook", "Employee handbook"],
  ["otherbox", "Other"],
];

const PAPERS = [
  { id: "samplelease", sort: "lease", drawer: "leases", name: "Warehouse lease", date: "2024-06-01", end: "2027-06-30", remind: "30", person: "Lantern Glass", text: "Warehouse lease for Lantern Glass. The quayhold clause lets the company use the north bay until 30 June 2027. Sample only." },
  { id: "sampleyard", sort: "lease", drawer: "leases", name: "Truck yard lease", date: "2025-01-15", end: "2028-01-14", person: "Quiet Dock", text: "Truck yard lease for Quiet Dock. Rent is a sample figure of 900.00 dollars a month. Sample only." },
  { id: "sampletax24", sort: "tax", drawer: "taxes", name: "Tax year 2024 summary", date: "2024-12-31", person: "Lantern Glass", text: "Tax year 2024 for Lantern Glass. This is a made-up summary, not a filed return. Sample only." },
  { id: "sampletax25", sort: "tax", drawer: "taxes", name: "Tax year 2025 summary", date: "2025-12-31", person: "Lantern Glass", text: "Tax year 2025 for Lantern Glass. This is a made-up summary, not a filed return. Sample only." },
  { id: "samplehire1", sort: "hire", drawer: "newhire", name: "Start packet", date: "2026-02-02", person: "Alex Moss", text: "Start packet for a made-up new hire at Lantern Glass. This is not a government form. Sample only." },
  { id: "samplehire2", sort: "hire", drawer: "newhire", name: "First-week list", date: "2026-02-02", person: "Alex Moss", text: "First-week list: keys, desk, and a tour of the dock. Made-up hire. Sample only." },
  { id: "samplehire3", sort: "hire", drawer: "newhire", name: "Desk note", date: "2026-02-03", person: "Alex Moss", text: "Desk note for the made-up hire. The desk is on the second floor. Sample only." },
  { id: "samplehire4", sort: "hire", drawer: "newhire", name: "Emergency card", date: "2026-02-03", person: "Alex Moss", text: "Emergency card for the made-up hire. Phone (217) 555-0142. Sample only." },
  { id: "samplecon1", sort: "contract", drawer: "contracts", name: "Salt supply contract", date: "2025-04-01", end: "2027-03-31", person: "Harbor Salt", text: "Salt supply contract with Harbor Salt. The price is a sample. Sample only." },
  { id: "samplecon2", sort: "contract", drawer: "contracts", name: "Glass install contract", date: "2025-05-12", person: "Cedar Mill", text: "Glass install contract with Cedar Mill for the front windows. Sample only." },
  { id: "samplecon3", sort: "contract", drawer: "contracts", name: "Coffee supply contract", date: "2025-08-01", person: "Blue Dock Coffee", text: "Coffee supply contract with Blue Dock Coffee for the break room. Sample only." },
  { id: "samplebill1", sort: "bill", drawer: "otherbox", name: "Harbor Salt bill", date: "2026-03-02", person: "Harbor Salt", text: "Harbor Salt invoice HS-2041. Amount 48.00 dollars. Due 2026-03-20. Sample only." },
  { id: "samplebill2", sort: "bill", drawer: "otherbox", name: "Cedar Mill bill", date: "2026-03-04", person: "Cedar Mill", text: "Cedar Mill invoice CM-118. Amount 86.40 dollars. Due 2026-03-28. Sample only." },
  { id: "samplebill3", sort: "bill", drawer: "otherbox", name: "Blue Dock bill", date: "2026-03-06", person: "Blue Dock Coffee", text: "Blue Dock Coffee invoice BD-77. Amount 24.00 dollars. Due 2026-03-21. Sample only." },
  { id: "samplescan1", sort: "scan", drawer: "otherbox", name: "Hard-to-read scan", date: "2026-01-09", hard: true, words: "warehouse dock scan", text: "blur .. dock .. amount not read" },
  { id: "sampleins1", sort: "insure", drawer: "insurance", name: "Liability policy", date: "2025-01-01", end: "2026-12-31", person: "Red Crate Mutual", text: "Liability policy for Lantern Glass. Policy number is a sample, LC-100. Sample only." },
  { id: "sampleins2", sort: "insure", drawer: "insurance", name: "Truck policy", date: "2025-01-01", end: "2026-12-31", person: "Red Crate Mutual", text: "Truck policy for one yard truck. Sample only." },
  { id: "sampleins3", sort: "insure", drawer: "insurance", name: "Glass policy", date: "2025-06-01", end: "2026-05-31", person: "Red Crate Mutual", text: "Glass policy for the front windows. Sample only." },
  { id: "sampleacc1", sort: "accident", drawer: "accident", name: "Near-miss note", date: "2026-01-20", person: "Dock lead", text: "Near-miss note. A pallet stopped short of the door. Nobody was hurt. This is not a claim. Sample only." },
  { id: "sampleunem", sort: "unemploy", drawer: "unemploy", name: "Claim cover", date: "2025-11-02", text: "Cover sheet for a made-up unemployment packet. Betty does not fill this in and does not give advice. Sample only." },
  { id: "sampleplan", sort: "plan", drawer: "planfile", name: "One-page plan", date: "2026-01-01", text: "One-page plan for Lantern Glass. Sell salt, glass, and coffee to nearby shops. Sample only." },
  { id: "samplehand", sort: "handbook", drawer: "handbook", name: "Handbook receipt", date: "2026-02-02", person: "Alex Moss", text: "The made-up hire received the employee handbook. Sample only." },
  { id: "samplelet1", sort: "letter", drawer: "otherbox", name: "Dock letter", date: "2026-02-18", text: "Letter from the dock office about a gate that sticks. Sample only." },
  { id: "samplelet2", sort: "letter", drawer: "otherbox", name: "Shop letter", date: "2026-02-20", text: "Letter from a nearby shop asking for a salt price. Sample only." },
  { id: "samplerecp", sort: "receipt", drawer: "otherbox", name: "Receipt note", date: "2026-03-01", person: "Elm Bakery", text: "Receipt note for buns from Elm Bakery. Amount 16.00 dollars. Sample only." },
];

export function demoCounts() {
  const counts = {};
  for (const row of PAPERS) counts[row.sort] = (counts[row.sort] || 0) + 1;
  return counts;
}

export function demoDrawerRows() {
  return DRAWERS.map(([id, name], index) => ({
    id,
    name,
    position: index,
    mode: "look",
    everyone: false,
    people: [],
    ask: null,
  }));
}

export function demoPaperRows() {
  return PAPERS.map((row) => ({
    id: row.id,
    drawer_id: row.drawer,
    name: row.name,
    kind: "txt",
    sample: true,
    status: "ready",
    card: {
      name: row.name,
      date: row.date || "",
      end: row.end || "",
      person: row.person || "",
      note: "",
      remind: row.remind || "",
      tags: [],
    },
    read: {
      v: 1,
      done: 1,
      total: 1,
      hard: row.hard === true,
      words: row.words || "",
      pages: [{ text: row.text, how: "sample", sure: row.hard ? 40 : 95, hard: row.hard === true }],
      read: true,
      answered: false,
    },
  }));
}

export function demoBytes(id) {
  const row = PAPERS.find((item) => item.id === id);
  return new TextEncoder().encode(row ? row.text : "");
}
