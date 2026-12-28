import "@testing-library/jest-dom/vitest";
import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { type ComponentProps, useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { AvatarStack } from "./AvatarStack";
import { Badge } from "./Badge";
import { Button, ButtonLink } from "./Button";
import { Checkbox } from "./Checkbox";
import { Chip } from "./Chip";
import { ChoiceCard } from "./ChoiceCard";
import { DatePicker } from "./DatePicker";
import { Field } from "./Field";
import { IconButton } from "./IconButton";
import { MultiSelect } from "./MultiSelect";
import { Notice } from "./Notice";
import { ProgressBar } from "./ProgressBar";
import { SegmentedControl } from "./SegmentedControl";
import { Select } from "./Select";
import { Sheet } from "./Sheet";
import { Switch } from "./Switch";
import { PasswordInput, TextInput, Textarea } from "./TextInput";
import { ToggleButton } from "./ToggleButton";

// jsdom reports the PrimeReact panels as hidden: they are queried with `hidden: true`

function formValues(container: HTMLElement) {
  return Object.fromEntries(new FormData(container.querySelector("form") as HTMLFormElement));
}

describe("Button", () => {
  it("is a primary, non submitting button by default", () => {
    render(<Button>Valider</Button>);
    const button = screen.getByRole("button", { name: "Valider" });
    expect(button).toHaveAttribute("type", "button");
    expect(button).toHaveClass("ui-button", "ui-button--primary");
    expect(button).not.toHaveClass("ui-button--compact", "ui-button--block");
  });

  it("applies variant, size and width", () => {
    render(
      <Button variant="text" compact block>
        Effacer
      </Button>,
    );
    expect(screen.getByRole("button")).toHaveClass(
      "ui-button--text",
      "ui-button--compact",
      "ui-button--block",
    );
  });

  it("takes an image or an element as icon, and can be disabled", () => {
    const onClick = vi.fn();
    const { container } = render(
      <>
        <Button icon="/icon.svg" onClick={onClick} type="submit" name="submit" disabled>
          Payer
        </Button>
        <Button icon={<i className="pi pi-times" />}>Effacer</Button>
      </>,
    );
    const button = screen.getByRole("button", { name: "Payer" });
    expect(button).toHaveAttribute("type", "submit");
    expect(button).toHaveAttribute("name", "submit");
    expect(button.querySelector("img.ui-button__icon")).toHaveAttribute("src", "/icon.svg");
    expect(container.querySelector(".ui-button__icon .pi-times")).toBeInTheDocument();
    fireEvent.click(button);
    expect(onClick).not.toHaveBeenCalled();
  });

  it("renders a link that looks like a button", () => {
    render(
      <ButtonLink href="/pay" variant="secondary">
        Payer
      </ButtonLink>,
    );
    const link = screen.getByRole("link", { name: "Payer" });
    expect(link).toHaveAttribute("href", "/pay");
    expect(link).toHaveClass("ui-button", "ui-button--secondary");
  });
});

describe("IconButton", () => {
  it("is named by its label", () => {
    const onClick = vi.fn();
    render(<IconButton icon="pi pi-times" label="Fermer" onClick={onClick} compact />);
    const button = screen.getByRole("button", { name: "Fermer" });
    expect(button).toHaveClass("ui-icon-button--compact");
    fireEvent.click(button);
    expect(onClick).toHaveBeenCalledOnce();
  });
});

describe("ToggleButton", () => {
  it("shows its state and count, except zero", () => {
    const { rerender } = render(
      <ToggleButton active count={2} countLabel="filtre(s) actif(s)" aria-expanded={false}>
        Filtres
      </ToggleButton>,
    );
    const button = screen.getByRole("button", { name: /Filtres.*2.*filtre\(s\) actif\(s\)/ });
    expect(button).toHaveClass("is-active");
    expect(button).toHaveAttribute("aria-expanded", "false");
    rerender(<ToggleButton count={0}>Filtres</ToggleButton>);
    expect(screen.getByRole("button")).toHaveTextContent(/^Filtres$/);
  });
});

describe("Field and TextInput", () => {
  it("links the label, help and errors to the control", () => {
    render(
      <Field id="email" label="E-mail" help="Celui du club" error={["Invalide"]} required>
        <TextInput type="email" name="email" />
      </Field>,
    );
    const input = screen.getByLabelText(/E-mail/);
    expect(input).toHaveAttribute("id", "email");
    expect(input).toHaveAttribute("name", "email");
    expect(input).toBeRequired();
    expect(input).toBeInvalid();
    expect(input).toHaveAccessibleDescription("Celui du club Invalide");
    expect(screen.getByRole("alert")).toHaveTextContent("Invalide");
  });

  it("is valid and has no description without help nor error", () => {
    render(
      <Field id="title" label="Titre" error={[]}>
        <TextInput />
      </Field>,
    );
    expect(screen.getByLabelText("Titre")).toBeValid();
    expect(screen.getByLabelText("Titre")).not.toHaveAttribute("aria-describedby");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
  });

  it("clears its value and keeps the focus", () => {
    function Example() {
      const [value, setValue] = useState("lac");
      return <TextInput aria-label="Titre" value={value} onChange={setValue} clearable />;
    }
    render(<Example />);
    fireEvent.click(screen.getByRole("button", { name: "Effacer" }));
    expect(screen.getByLabelText("Titre")).toHaveValue("");
    expect(screen.getByLabelText("Titre")).toHaveFocus();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("shows and hides the password", () => {
    render(
      <Field id="password" label="Mot de passe">
        <PasswordInput name="password" autoComplete="current-password" />
      </Field>,
    );
    const input = screen.getByLabelText("Mot de passe");
    expect(input).toHaveAttribute("type", "password");
    fireEvent.click(screen.getByRole("button", { name: "Afficher le mot de passe" }));
    expect(input).toHaveAttribute("type", "text");
    expect(screen.getByRole("button", { name: "Masquer le mot de passe" })).toHaveAttribute(
      "aria-pressed",
      "true",
    );
  });

  it("renders a textarea", () => {
    render(
      <Field id="reason" label="Message">
        <Textarea name="reason" />
      </Field>,
    );
    expect(screen.getByLabelText("Message")).toHaveAttribute("rows", "3");
  });
});

describe("Select", () => {
  it("sends the chosen value under its name", async () => {
    function Example() {
      const [value, setValue] = useState("1");
      return (
        <form>
          <Field id="gender" label="Genre">
            <Select
              name="gender"
              options={[
                { value: "1", label: "Femme" },
                { value: "2", label: "Homme" },
              ]}
              value={value}
              onChange={setValue}
            />
          </Field>
        </form>
      );
    }
    const { container } = render(<Example />);
    expect(formValues(container)).toEqual({ gender: "1" });
    fireEvent.click(container.querySelector(".ui-select") as Element);
    fireEvent.click(await screen.findByRole("option", { name: "Homme", hidden: true }));
    expect(formValues(container)).toEqual({ gender: "2" });
    expect(screen.getByLabelText("Genre")).toHaveValue("Homme");
  });
});

describe("DatePicker", () => {
  function Example(props: Partial<ComponentProps<typeof DatePicker>>) {
    const [date, setDate] = useState<Date | null>(new Date(1990, 4, 12));
    return (
      <form>
        <Field id="birth" label="Naissance" error="Trop tôt">
          <DatePicker value={date} onChange={setDate} {...props} />
        </Field>
      </form>
    );
  }

  it("shows a French date and sends an ISO one", () => {
    const { container } = render(<Example name="birth" />);
    const input = screen.getByLabelText("Naissance");
    expect(input).toHaveValue("12/05/1990");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("Trop tôt");
    expect(formValues(container)).toEqual({ birth: "1990-05-12" });
  });

  it("refuses the form until the typed text is a date", () => {
    const { container } = render(<Example name="birth" />);
    const input = screen.getByLabelText<HTMLInputElement>("Naissance");
    fireEvent.input(input, { target: { value: "12/05/19" } });
    expect(input).toHaveValue("12/05/19");
    expect(input.validationMessage).toContain("jj/mm/aaaa");
    expect(formValues(container)).toEqual({ birth: "" });
    fireEvent.input(input, { target: { value: "03/11/1985" } });
    expect(input.validationMessage).toBe("");
    expect(formValues(container)).toEqual({ birth: "1985-11-03" });
  });

  it("opens on click, keeps the focus in the input and offers the years", async () => {
    render(<Example yearRange={[1950, 2000]} />);
    const input = screen.getByLabelText("Naissance");
    fireEvent.click(input);
    expect(await screen.findByRole("option", { name: "1950", hidden: true })).toBeInTheDocument();
    expect(input).toHaveFocus();
    fireEvent.keyDown(input, { key: "Escape" });
    await waitFor(() =>
      expect(screen.queryByRole("option", { hidden: true })).not.toBeInTheDocument(),
    );
  });

  const panel = () => document.querySelector(".ui-datepicker__panel");
  const closed = () => waitFor(() => expect(panel()).not.toBeInTheDocument());

  async function openCalendar() {
    render(<Example />);
    const input = screen.getByLabelText("Naissance");
    fireEvent.click(input);
    // Outside clicks are heard once the opening transition is over
    await waitFor(() => expect(panel()).toHaveClass("p-connected-overlay-enter-done"));
    return input;
  }

  it("closes on a click outside", async () => {
    await openCalendar();
    fireEvent.mouseDown(document.body);
    await closed();
  });

  it("closes on a picked day, and stays closed on Escape", async () => {
    const input = await openCalendar();
    fireEvent.click(screen.getByText("20"));
    await closed();
    expect(input).toHaveValue("20/05/1990");
    expect(input).toHaveFocus();
    fireEvent.keyDown(input, { key: "Escape", code: "Escape" });
    // Nothing to wait for: an opening would be in the page at once
    expect(panel()).not.toBeInTheDocument();
  });

  it("closes when Tab leaves the field", async () => {
    const input = await openCalendar();
    fireEvent.keyDown(input, { key: "Tab", code: "Tab" });
    await closed();
  });

  it("closes on « Effacer » and keeps the focus in the input", async () => {
    const input = await openCalendar();
    const clear = screen.getByRole("button", { name: "Clear", hidden: true });
    clear.focus();
    fireEvent.click(clear);
    await closed();
    expect(input).toHaveValue("");
    expect(input).toHaveFocus();
  });
});

describe("MultiSelect", () => {
  const groups = [
    {
      label: "Montagne",
      items: [
        { id: "alpi", name: "Alpinisme", icon: "/alpi.svg" },
        { id: "ski", name: "Ski" },
      ],
    },
    { label: "Services", items: [{ id: "bar", name: "Bar" }] },
  ];

  function Example({ initial = [], maxChips }: { initial?: string[]; maxChips?: number }) {
    const [value, setValue] = useState(initial);
    return (
      <MultiSelect
        label="Activités"
        placeholder="Toutes"
        groups={groups}
        value={value}
        onChange={setValue}
        maxChips={maxChips}
      />
    );
  }

  it("chooses options in the order of the list and checks whole groups", async () => {
    render(<Example initial={["bar"]} />);
    fireEvent.click(screen.getByRole("button", { name: "Activités : Bar" }));
    fireEvent.click(await screen.findByLabelText("Alpinisme"));
    expect(screen.getByRole("button", { name: "Activités : Alpinisme, Bar" })).toBeInTheDocument();
    const group = screen.getByLabelText<HTMLInputElement>("Montagne", { selector: "input" });
    expect(group.indeterminate).toBe(true);
    fireEvent.click(group);
    expect(
      screen.getByRole("button", { name: "Activités : Alpinisme, Ski, Bar" }),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Effacer", hidden: true }));
    expect(screen.getByRole("button", { name: "Activités : Toutes" })).toBeInTheDocument();
  });

  it("moves the focus into the panel, and back with Escape", async () => {
    render(<Example />);
    const trigger = screen.getByRole("button", { name: "Activités : Toutes" });
    fireEvent.click(trigger);
    const first = await screen.findByLabelText("Montagne", { selector: "input" });
    await waitFor(() => expect(first).toHaveFocus());
    expect(trigger).toHaveAttribute("aria-expanded", "true");
    fireEvent.keyDown(first, { key: "Escape" });
    expect(trigger).toHaveFocus();
    await waitFor(() => expect(trigger).toHaveAttribute("aria-expanded", "false"));
  });

  it("removes a choice from its chip, and counts them above the maximum", () => {
    const { unmount } = render(<Example initial={["ski"]} />);
    fireEvent.click(screen.getByRole("button", { name: "Retirer Ski" }));
    expect(screen.getByRole("button", { name: "Activités : Toutes" })).toHaveFocus();
    unmount();
    render(<Example initial={["ski", "bar"]} maxChips={1} />);
    expect(screen.getByText("2 sélectionnés")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Retirer Ski" })).not.toBeInTheDocument();
  });
});

describe("Checkbox, Switch, SegmentedControl and ChoiceCard", () => {
  it("sends a checked box and shows its error", () => {
    const { container } = render(
      <form>
        <Checkbox id="terms" name="terms" label="J'accepte" error="Obligatoire" />
      </form>,
    );
    const box = screen.getByRole("checkbox", { name: "J'accepte" });
    expect(box).toBeInvalid();
    expect(box).toHaveAccessibleDescription("Obligatoire");
    expect(formValues(container)).toEqual({});
    fireEvent.click(box);
    expect(formValues(container)).toEqual({ terms: "y" });
  });

  it("switches a setting", () => {
    const onChange = vi.fn();
    render(
      <Switch checked={false} onChange={onChange}>
        Annulées
      </Switch>,
    );
    fireEvent.click(screen.getByRole("switch", { name: "Annulées", checked: false }));
    expect(onChange).toHaveBeenCalledWith(true);
  });

  it("chooses a view", () => {
    const onChange = vi.fn();
    render(
      <SegmentedControl
        label="Affichage"
        value="cards"
        onChange={onChange}
        options={[
          { value: "cards", label: "Cartes", icon: <i className="pi pi-th-large" /> },
          { value: "list", label: "Liste", icon: <i className="pi pi-list" /> },
        ]}
      />,
    );
    const group = within(screen.getByRole("group", { name: "Affichage" }));
    expect(group.getByRole("button", { name: "Cartes", pressed: true })).toBeInTheDocument();
    fireEvent.click(group.getByRole("button", { name: "Liste", pressed: false }));
    expect(onChange).toHaveBeenCalledWith("list");
  });

  it("chooses a card", () => {
    const onChange = vi.fn();
    render(<ChoiceCard name="price" value="a" label="Adulte" aside="10 €" onChange={onChange} />);
    fireEvent.click(screen.getByRole("radio", { name: "Adulte 10 €" }));
    expect(onChange).toHaveBeenCalledWith("a");
  });
});

describe("Badge and Chip", () => {
  it("renders its variant and icon", () => {
    const { container } = render(
      <Badge variant="overlay" icon="/time.svg">
        8h
      </Badge>,
    );
    expect(screen.getByText("8h")).toHaveClass("ui-badge", "ui-badge--overlay");
    expect(container.querySelector("img")).toHaveAttribute("src", "/time.svg");
  });

  it("moves the focus to the next chip once removed", () => {
    const onRemove = vi.fn();
    render(
      <div>
        <Chip onRemove={onRemove}>Un</Chip>
        <Chip onRemove={vi.fn()}>Deux</Chip>
      </div>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Retirer Un" }));
    expect(onRemove).toHaveBeenCalledOnce();
    expect(screen.getByRole("button", { name: "Retirer Deux" })).toHaveFocus();
  });
});

describe("Notice", () => {
  it("announces an alert with its icon", () => {
    const { container } = render(
      <Notice variant="danger" icon="/alert.svg" live="alert">
        Attention
      </Notice>,
    );
    expect(screen.getByRole("alert")).toHaveClass("ui-notice--danger");
    expect(container.querySelector("img")).toHaveAttribute("src", "/alert.svg");
  });

  it("is a polite status when asked", () => {
    render(<Notice live="status">Chargement</Notice>);
    expect(screen.getByRole("status")).toHaveTextContent("Chargement");
  });
});

describe("ProgressBar", () => {
  it("fills in proportion and never overflows", () => {
    const { container, rerender } = render(<ProgressBar value={3} max={10} />);
    const width = () => container.querySelector<HTMLElement>(".ui-progress__fill")?.style.width;
    expect(width()).toBe("30%");
    rerender(<ProgressBar value={15} max={10} tone="danger" />);
    expect(width()).toBe("100%");
    expect(container.firstChild).toHaveClass("ui-progress--danger");
    rerender(<ProgressBar value={1} max={0} />);
    expect(width()).toBe("0%");
  });
});

describe("AvatarStack", () => {
  it("shows at most `max` avatars and the empty places", () => {
    const people = Array.from({ length: 8 }, (_, i) => ({
      id: i,
      name: `Membre ${i}`,
      avatarUrl: `/a${i}.png`,
    }));
    const { container } = render(<AvatarStack people={people} emptySlots={2} max={6} />);
    expect(container.querySelectorAll(".ui-avatars__avatar")).toHaveLength(6);
    expect(container.querySelectorAll(".ui-avatars__slot")).toHaveLength(2);
  });
});

describe("Sheet", () => {
  function renderSheet() {
    const onClose = vi.fn();
    render(
      <Sheet id="demo" title="Titre" onClose={onClose} footer={<Button>Valider</Button>}>
        Contenu
        <MultiSelect
          label="Labels"
          placeholder="Tous"
          options={[{ id: "a", name: "Découverte" }]}
          value={[]}
          onChange={vi.fn()}
        />
      </Sheet>,
    );
    return { onClose, dialog: screen.getByRole("dialog", { name: "Titre" }) };
  }

  it("is a modal dialog with actions", () => {
    const showModal = vi.spyOn(HTMLDialogElement.prototype, "showModal");
    const { dialog } = renderSheet();
    expect(showModal).toHaveBeenCalledOnce();
    expect(within(dialog).getByRole("button", { name: "Valider" })).toBeInTheDocument();
    showModal.mockRestore();
  });

  it("closes with the cross, Escape and the veil, not with a drag ending on the veil", () => {
    const { onClose, dialog } = renderSheet();
    fireEvent.click(screen.getByRole("button", { name: "Fermer" }));
    fireEvent(dialog, new Event("cancel", { cancelable: true }));
    fireEvent.mouseDown(dialog);
    fireEvent.click(dialog);
    expect(onClose).toHaveBeenCalledTimes(3);
    fireEvent.mouseDown(screen.getByText("Contenu"));
    fireEvent.click(dialog);
    expect(onClose).toHaveBeenCalledTimes(3);
  });

  it("opens the lists inside itself, the page behind being inert", async () => {
    const { dialog } = renderSheet();
    fireEvent.click(screen.getByRole("button", { name: "Labels : Tous" }));
    expect(await within(dialog).findByLabelText("Découverte")).toBeInTheDocument();
  });

  describe("with a closing animation", () => {
    function animate() {
      let finish = () => {};
      let cancel = () => {};
      const finished = new Promise<void>((resolve, reject) => {
        finish = resolve;
        cancel = reject;
      });
      const rendered = renderSheet();
      rendered.dialog.getAnimations = () => [{ finished } as unknown as Animation];
      return { ...rendered, finish, cancel };
    }

    const cross = () => screen.getByRole("button", { name: "Fermer" });

    it("calls onClose once, when the animation is over", async () => {
      const { onClose, dialog, finish } = animate();
      fireEvent.click(cross());
      fireEvent.click(cross());
      fireEvent(dialog, new Event("cancel", { cancelable: true }));
      expect(dialog).toHaveClass("ui-sheet--closing");
      expect(onClose).not.toHaveBeenCalled();
      await act(async () => finish());
      expect(onClose).toHaveBeenCalledOnce();
    });

    it("still closes when the animation is interrupted", async () => {
      const { onClose, cancel } = animate();
      fireEvent.click(cross());
      await act(async () => cancel());
      expect(onClose).toHaveBeenCalledOnce();
    });
  });
});
