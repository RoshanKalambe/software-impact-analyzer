export default function VersionSelect({ versions, value, onChange, label = "Version" }) {
    return (
        <label className="field">
            <span>{label}</span>
            <select value={value ?? ""} onChange={(e) => onChange(Number(e.target.value))}>
                <option value="">Select...</option>
                {versions.map((v) => (
                    <option key={v.version_id} value={v.version_id}>
                        v{v.version_number}
                        {v.original_filename ? ` — ${v.original_filename}` : ""}
                    </option>
                ))}
            </select>
        </label>
    );
}
