import "./ui.scss";
import {
  type MouseEvent,
  type ReactNode,
  createContext,
  useContext,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { IconButton } from "./IconButton";

const InSheetContext = createContext(false);

/**
 * Where a list or a calendar opens: at the end of the page, or in `slot` inside
 * a Sheet, because the page behind a Sheet cannot be used. Render `slot` after
 * the field.
 */
export function useOverlayParent() {
  const inSheet = useContext(InSheetContext);
  const [element, setElement] = useState<HTMLDivElement | null>(null);
  return {
    appendTo: inSheet ? element : document.body,
    slot: inSheet && <div ref={setElement} />,
  };
}

interface SheetProps {
  id: string;
  title: string;
  /**
   * Called by the cross, Escape and a click on the veil, once the closing
   * animation is over. The parent then removes the Sheet.
   */
  onClose: () => void;
  /** Actions of the sheet. When they belong to a form, use SheetActions inside it instead. */
  footer?: ReactNode;
  children: ReactNode;
}

/** Row of actions at the end of a sheet, stacked on phones with the main one on top. */
export function SheetActions({ children }: { children: ReactNode }) {
  return <div className="ui-sheet__actions">{children}</div>;
}

/** Short task above the page: a dialog on large screens, a drawer on phones. */
export function Sheet({ id, title, onClose, footer, children }: SheetProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const pressedOnVeil = useRef(false);
  const closing = useRef(false);

  useLayoutEffect(() => {
    const dialog = dialogRef.current;
    dialog?.showModal();
    // Closing it before it is removed gives the focus back to the opener
    return () => dialog?.close();
  }, []);

  // The panel fills the dialog: what is hit on the dialog itself is the veil
  const isVeil = (event: MouseEvent) => event.target === dialogRef.current;

  // The stylesheet decides how it leaves: without any animation (reduced motion,
  // jsdom) it closes at once
  const close = () => {
    const dialog = dialogRef.current;
    if (!dialog || closing.current) {
      return;
    }
    dialog.classList.add("ui-sheet--closing");
    const animations = dialog.getAnimations?.() ?? [];
    if (animations.length === 0) {
      onClose();
      return;
    }
    closing.current = true;
    // A cancelled animation settles too, so closing never hangs
    Promise.allSettled(animations.map((animation) => animation.finished)).then(
      // Nothing left to close when it was removed in the meantime
      () => dialogRef.current && onClose(),
    );
  };

  const headingId = `${id}-title`;

  return (
    // biome-ignore lint/a11y/useKeyWithClickEvents: the keyboard closes it with Escape (onCancel)
    <dialog
      ref={dialogRef}
      id={id}
      className="ui-sheet"
      aria-labelledby={headingId}
      onCancel={(event) => {
        event.preventDefault();
        close();
      }}
      // The browser may close the dialog without a cancelable event
      onClose={() => !dialogRef.current?.open && onClose()}
      onMouseDown={(event) => {
        pressedOnVeil.current = isVeil(event);
      }}
      onClick={(event) => pressedOnVeil.current && isVeil(event) && close()}
    >
      <div className="ui-sheet__panel">
        <div className="ui-sheet__handle" aria-hidden="true" />
        <div className="ui-sheet__header">
          <h2 id={headingId} className="ui-sheet__title">
            {title}
          </h2>
          <IconButton icon="pi pi-times" label="Fermer" onClick={close} />
        </div>
        <InSheetContext.Provider value={true}>{children}</InSheetContext.Provider>
        {footer && <SheetActions>{footer}</SheetActions>}
      </div>
    </dialog>
  );
}
