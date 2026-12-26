import { Button } from "@/components/ui/Button";
import { Sheet } from "@/components/ui/Sheet";
import { MODAL_TITLES, ModalBody, type ModalView } from "@/islands/EventPage/EventPageModals";
import { RegistrationCard } from "@/islands/EventPage/RegistrationCard";
import type { EventPageProps } from "@/types/eventPage";
import { useState } from "react";

/** Views of the drawer: the summary of the registration, or one of the registration steps. */
export type DrawerView = "summary" | ModalView;

interface RegistrationDrawerProps {
  props: EventPageProps;
  initialView: DrawerView;
  onClose: () => void;
}

/**
 * The whole registration step on phones, in one bottom sheet.
 *
 * It opens on the summary (places, conditions, prices) or directly on a step, and
 * the steps go back to the summary instead of stacking dialogs.
 */
export function RegistrationDrawer({ props, initialView, onClose }: RegistrationDrawerProps) {
  const [view, setView] = useState<DrawerView>(initialView);
  const backToSummary = () => setView("summary");

  return (
    <Sheet
      id="registration-drawer"
      title={view === "summary" ? "Inscription" : MODAL_TITLES[view]}
      onClose={onClose}
    >
      {view === "summary" ? (
        <RegistrationCard
          props={props}
          variant="drawer"
          onOpenModal={(modal) => setView(modal ?? "summary")}
        />
      ) : (
        <>
          <Button
            variant="text"
            compact
            className="collective-drawer-back"
            icon={props.icons.back}
            onClick={backToSummary}
          >
            Retour
          </Button>
          <ModalBody view={view} props={props} onClose={backToSummary} />
        </>
      )}
    </Sheet>
  );
}
