// 팀 역할 카드에 쓰는 선 그림. 색은 글자색(currentColor)을 따르므로, 쓰는 곳에서 역할 색을 글자색으로 지정합니다.
const PATHS = {
  "기획 및 발표": (
    <>
      <path d="M9 17.5h6M10 21h4" />
      <path d="M12 3a6 6 0 0 0-3.6 10.8c.7.5 1.1 1.2 1.1 2v.7h5v-.7c0-.8.4-1.5 1.1-2A6 6 0 0 0 12 3z" />
    </>
  ),
  "시스템 구현": <path d="M8 7l-5 5 5 5M16 7l5 5-5 5M14 5l-4 14" />,
  "자료 조사": (
    <>
      <circle cx="10.5" cy="10.5" r="6.5" />
      <path d="M15.5 15.5L21 21M8 13v-2M10.5 13V8M13 13v-3" />
    </>
  ),
  "사용성 검증": (
    <>
      <rect x="6" y="2.5" width="12" height="19" rx="2.5" />
      <path d="M9.5 12.5l2 2 3.5-4.5M11 18.5h2" />
    </>
  ),
};

export default function RoleIcon({ title, className = "h-6 w-6" }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className={className}
    >
      {PATHS[title]}
    </svg>
  );
}

