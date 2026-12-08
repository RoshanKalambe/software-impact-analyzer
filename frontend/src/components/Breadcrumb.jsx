import { Link } from "react-router-dom";
import { ChevronRight, Home } from "lucide-react";

// items: [{ label, to? }] — last item is current page (not linked)
export default function Breadcrumb({ items = [] }) {
    return (
        <nav className="breadcrumb">
            <Link to="/" className="breadcrumb-home"><Home size={13} /></Link>
            {items.map((item, i) => (
                <span key={i} className="breadcrumb-item">
                    <ChevronRight size={12} className="breadcrumb-sep" />
                    {item.to && i < items.length - 1 ? (
                        <Link to={item.to}>{item.label}</Link>
                    ) : (
                        <span className="breadcrumb-current">{item.label}</span>
                    )}
                </span>
            ))}
        </nav>
    );
}
