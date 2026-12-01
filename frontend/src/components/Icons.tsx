// Ícones SVG inline (sem dependências externas).
type P = { className?: string };
const base = (path: React.ReactNode) =>
  function Icon({ className = "h-4 w-4" }: P) {
    return (
      <svg className={className} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth={1.8}
        strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{path}</svg>
    );
  };

export const BedIcon = base(<><path d="M3 18v-6a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2v6" /><path d="M3 14h18" /><path d="M6 10V7a1 1 0 0 1 1-1h4a1 1 0 0 1 1 1v3" /><path d="M3 18v2M21 18v2" /></>);
export const BathIcon = base(<><path d="M4 12h16v3a4 4 0 0 1-4 4H8a4 4 0 0 1-4-4v-3Z" /><path d="M6 12V5a2 2 0 0 1 3.4-1.4" /><path d="M7 19l-1 2M17 19l1 2" /></>);
export const CarIcon = base(<><path d="M5 16V11l2-5h10l2 5v5" /><path d="M3 16h18v2H3z" /><circle cx="7.5" cy="13.5" r=".8" /><circle cx="16.5" cy="13.5" r=".8" /></>);
export const AreaIcon = base(<><path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" /></>);
export const PinIcon = base(<><path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21Z" /><circle cx="12" cy="9.5" r="2.5" /></>);
export const ExternalIcon = base(<><path d="M14 4h6v6" /><path d="M20 4l-9 9" /><path d="M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" /></>);
export const SearchIcon = base(<><circle cx="11" cy="11" r="7" /><path d="m20 20-3.5-3.5" /></>);
export const FilterIcon = base(<><path d="M4 6h16M7 12h10M10 18h4" /></>);
export const CloseIcon = base(<><path d="M6 6l12 12M18 6 6 18" /></>);
export const ChevronLeft = base(<path d="m15 18-6-6 6-6" />);
export const ChevronRight = base(<path d="m9 18 6-6-6-6" />);
export const HomeIcon = base(<><path d="M3 11 12 4l9 7" /><path d="M5 10v10h14V10" /><path d="M10 20v-6h4v6" /></>);
export const CameraIcon = base(<><path d="M4 8h3l2-3h6l2 3h3v11H4z" /><circle cx="12" cy="13" r="3.5" /></>);
export const SparkIcon = base(<path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5 18 18M6 18l2.5-2.5M15.5 8.5 18 6" />);
export const BuildingIcon = base(<><path d="M4 21V5a1 1 0 0 1 1-1h9a1 1 0 0 1 1 1v16" /><path d="M15 9h4a1 1 0 0 1 1 1v11" /><path d="M8 8h3M8 12h3M8 16h3M3 21h18" /></>);
export const MenuIcon = base(<path d="M4 7h16M4 12h16M4 17h16" />);
