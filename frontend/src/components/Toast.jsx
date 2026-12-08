import { useEffect, useState } from "react";
import { CheckCircle2, XCircle, Info, X } from "lucide-react";

// Usage: import { toast } from "../components/Toast";  toast.success("...")
let counter = 0;

export function toast(type, message, duration = 4000) {
    const id = ++counter;
    window.dispatchEvent(
        new CustomEvent("app-toast", { detail: { id, type, message, duration } })
    );
}

toast.success = (m, d) => toast("success", m, d);
toast.error = (m, d) => toast("error", m, d);
toast.info = (m, d) => toast("info", m, d);

const ICONS = {
    success: <CheckCircle2 size={16} />,
    error: <XCircle size={16} />,
    info: <Info size={16} />,
};

export function ToastHost() {
    const [toasts, setToasts] = useState([]);

    useEffect(() => {
        const handler = (e) => {
            const t = e.detail;
            setToasts((prev) => [...prev, t]);
            setTimeout(() => {
                setToasts((prev) => prev.filter((x) => x.id !== t.id));
            }, t.duration);
        };
        window.addEventListener("app-toast", handler);
        return () => window.removeEventListener("app-toast", handler);
    }, []);

    const dismiss = (id) => setToasts((prev) => prev.filter((x) => x.id !== id));

    return (
        <div className="toast-container">
            {toasts.map((t) => (
                <div key={t.id} className={`toast toast-${t.type}`}>
                    {ICONS[t.type] || ICONS.info}
                    <span>{t.message}</span>
                    <button className="toast-close" onClick={() => dismiss(t.id)}>
                        <X size={13} />
                    </button>
                </div>
            ))}
        </div>
    );
}
