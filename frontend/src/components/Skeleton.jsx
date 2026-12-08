export default function Skeleton({ width = "100%", height = 14, style = {} }) {
    return (
        <div
            className="skeleton"
            style={{ width, height, ...style }}
        />
    );
}

export function SkeletonTable({ rows = 5, cols = 4 }) {
    return (
        <div className="card" style={{ padding: 8 }}>
            {Array.from({ length: rows }).map((_, r) => (
                <div key={r} style={{ display: "flex", gap: 16, padding: "10px 12px" }}>
                    {Array.from({ length: cols }).map((_, c) => (
                        <Skeleton key={c} height={12} style={{ flex: c === 0 ? 2 : 1 }} />
                    ))}
                </div>
            ))}
        </div>
    );
}
