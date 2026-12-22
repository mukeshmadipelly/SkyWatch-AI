import { useEffect, useRef, type ReactNode } from "react";

export function Modal({
  label,
  onClose,
  drawer,
  children,
}: {
  label: string;
  onClose: () => void;
  drawer?: boolean;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current!;
    dialog.showModal();
    return () => dialog.close();
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={label}
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className={drawer ? "mr-0 h-dvh max-h-none w-full max-w-xl" : "max-w-[96vw]"}
    >
      {children}
    </dialog>
  );
}
