export default function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 36 36" width="34" height="34" fill="none">
        <rect width="36" height="36" rx="10" fill="#6946ee" />
        <path
          d="M9 25v-8m8 8V12m8 13V7"
          stroke="white"
          strokeWidth="4"
          strokeLinecap="round"
        />
        <path d="m23 8 2-3 2 3" fill="#fff" />
      </svg>
      RetailMind <span>AI</span>
    </span>
  );
}
