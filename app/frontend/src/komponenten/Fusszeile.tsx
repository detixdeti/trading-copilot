interface Props {
  text: string | null;
}

export default function Fusszeile({ text }: Props) {
  if (!text) return null;
  return (
    <div className="px-2 py-1 text-xs text-slate-500 border-t border-slate-800">
      {text}
    </div>
  );
}
