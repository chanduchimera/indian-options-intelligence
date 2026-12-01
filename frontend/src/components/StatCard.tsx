export function StatCard({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint?: string;
}) {
  return (
    <div className="rounded-lg border border-line bg-panel/80 p-4">
      <p className="text-xs uppercase tracking-[0.16em] text-mute">{label}</p>
      <p className="mt-2 text-lg font-semibold capitalize">{value.replaceAll("_", " ")}</p>
      {hint && <p className="mt-1 text-xs text-mute">{hint}</p>}
    </div>
  );
}

export function InstrumentTabs({
  value,
  onChange,
  options = ["NIFTY", "BANKNIFTY", "SENSEX"],
}: {
  value: string;
  onChange: (v: string) => void;
  options?: string[];
}) {
  return (
    <div className="flex flex-wrap gap-2">
      {options.map((sym) => (
        <button
          key={sym}
          type="button"
          onClick={() => onChange(sym)}
          className={`rounded-md px-3 py-2 text-sm ${
            value === sym ? "bg-accent font-semibold text-canvas" : "border border-line bg-panel"
          }`}
        >
          {sym}
        </button>
      ))}
    </div>
  );
}

export function ConditionTable({
  rows,
}: {
  rows: { condition?: unknown; result?: unknown; evidence?: unknown; mandatory?: unknown }[];
}) {
  if (!rows.length) return <p className="text-sm text-mute">No conditions yet.</p>;
  return (
    <div className="overflow-x-auto rounded-lg border border-line">
      <table className="w-full text-left text-sm">
        <thead className="bg-elevated text-mute">
          <tr>
            <th className="px-3 py-2">Condition</th>
            <th className="px-3 py-2">Result</th>
            <th className="px-3 py-2">Evidence</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={String(row.condition)} className="border-t border-line">
              <td className="px-3 py-2 capitalize">{String(row.condition).replaceAll("_", " ")}</td>
              <td
                className={`px-3 py-2 font-medium ${
                  String(row.result) === "PASS"
                    ? "text-ok"
                    : String(row.result) === "FAIL"
                      ? "text-danger"
                      : "text-warn"
                }`}
              >
                {String(row.result)}
              </td>
              <td className="px-3 py-2 text-mute">{String(row.evidence)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function PaperBanner({ text }: { text: string }) {
  return (
    <div className="rounded-lg border border-line bg-elevated/80 px-4 py-3 text-sm text-mute">{text}</div>
  );
}
