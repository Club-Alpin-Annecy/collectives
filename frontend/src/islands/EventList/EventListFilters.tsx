import { searchLeaders } from "@/api/events";
import { Button } from "@/components/ui/Button";
import { Chip } from "@/components/ui/Chip";
import { ControlBox } from "@/components/ui/ControlBox";
import { DatePicker } from "@/components/ui/DatePicker";
import { Field, useFieldControl } from "@/components/ui/Field";
import { MultiSelect } from "@/components/ui/MultiSelect";
import { SegmentedControl } from "@/components/ui/SegmentedControl";
import { Sheet, useOverlayParent } from "@/components/ui/Sheet";
import { Switch } from "@/components/ui/Switch";
import { TextInput } from "@/components/ui/TextInput";
import { ToggleButton } from "@/components/ui/ToggleButton";
import type { ActivityGroup, EventFiltersState, NamedOption } from "@/types/event";
import { AutoComplete, type AutoCompleteCompleteEvent } from "primereact/autocomplete";
import { useMemo, useState } from "react";

const LEGACY_SERVICES = "__services";
// $ui-screen-phone
const PHONE_QUERY = "(max-width: 700px)";

const EMPTY_FILTERS: EventFiltersState = {
  activities: [],
  eventTypes: [],
  eventTags: [],
  date: null,
  title: "",
  leader: "",
  displayCancelled: false,
};

const isSet = (value: unknown): boolean =>
  Array.isArray(value) ? value.length > 0 : Boolean(value);

const iconUrl = (name: string) => `/static/caf/icon/${name}.svg`;

const withIcon = (option: NamedOption) => ({ ...option, icon: iconUrl(option.id) });

export function normalizeSavedActivities(saved: string[], groups: ActivityGroup[]): string[] {
  const known = new Set(groups.flatMap((group) => group.items.map((item) => item.id)));
  const services =
    groups.find((group) => group.kind === "Service")?.items.map((item) => item.id) || [];

  return saved
    .flatMap((id) => (id === LEGACY_SERVICES ? services : [id]))
    .filter((id) => known.has(id));
}

export function pruneUnknownOptions(
  selected: string[] | undefined,
  options: NamedOption[],
): string[] {
  return (selected || []).filter((id) => options.some((option) => option.id === id));
}

export type EventListViewMode = "cards" | "list";

interface LeaderInputProps {
  value: string;
  onChange: (leader: string) => void;
  compact?: boolean;
}

/** Name of a leader, with suggestions. */
function LeaderInput({ value, onChange, compact }: LeaderInputProps) {
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const { id } = useFieldControl({});
  const { appendTo, slot } = useOverlayParent();

  const complete = async ({ query }: AutoCompleteCompleteEvent) => {
    if (!query) {
      return;
    }
    const results = await searchLeaders(query);
    setSuggestions(results.map((item) => item.full_name));
  };

  return (
    <>
      <ControlBox icon={<i className="pi pi-user" />} compact={compact}>
        <AutoComplete
          inputId={id}
          value={value}
          suggestions={suggestions}
          completeMethod={complete}
          onChange={(event) => onChange(event.value || "")}
          placeholder="Nom de l'encadrant"
          appendTo={appendTo}
          panelClassName="ui-panel"
        />
      </ControlBox>
      {slot}
    </>
  );
}

function ResetButton({ onClick }: { onClick: () => void }) {
  return (
    <Button variant="text" compact icon={<i className="pi pi-times" />} onClick={onClick}>
      <span>
        Tout effacer<span className="visually-hidden"> les filtres</span>
      </span>
    </Button>
  );
}

export interface EventListFiltersProps {
  filters: EventFiltersState;
  activityGroups: ActivityGroup[];
  eventTypes: NamedOption[];
  eventTags: NamedOption[];
  viewMode: EventListViewMode;
  onFiltersChange: (next: EventFiltersState) => void;
  onViewModeChange: (mode: EventListViewMode) => void;
}

export function EventListFilters({
  filters,
  activityGroups,
  eventTypes,
  eventTags,
  viewMode,
  onFiltersChange,
  onViewModeChange,
}: EventListFiltersProps) {
  // Where the advanced filters are open: in the page, or in a drawer on phones
  const [advancedIn, setAdvancedIn] = useState<"page" | "sheet" | null>(null);

  const activityOptions = useMemo(
    () =>
      activityGroups.map((group) => ({
        label: group.label,
        items: group.items.map(({ id, name, icon }) => ({ id, name, icon: iconUrl(icon) })),
      })),
    [activityGroups],
  );
  const typeOptions = useMemo(() => eventTypes.map(withIcon), [eventTypes]);
  const tagOptions = useMemo(() => eventTags.map(withIcon), [eventTags]);

  const advancedCount = [
    filters.eventTypes,
    filters.eventTags,
    filters.date,
    filters.leader,
    filters.displayCancelled,
  ].filter(isSet).length;
  const hasFilters = advancedCount > 0 || isSet(filters.activities) || isSet(filters.title);

  const updateFilters = (patch: Partial<EventFiltersState>) =>
    onFiltersChange({ ...filters, ...patch });
  const resetFilters = () => onFiltersChange(EMPTY_FILTERS);

  const toggleAdvanced = () => {
    if (advancedIn) {
      setAdvancedIn(null);
      return;
    }
    setAdvancedIn(window.matchMedia?.(PHONE_QUERY).matches ? "sheet" : "page");
  };

  const compact = advancedIn === "page";
  const advancedFields = (
    <div className="collectives-list-filters-grid">
      <Field id="filter-type" label="Type d'événement">
        <MultiSelect
          label="Filtrer par type d'événement"
          placeholder="Tous types"
          options={typeOptions}
          value={filters.eventTypes}
          onChange={(eventTypes) => updateFilters({ eventTypes })}
          maxChips={1}
          compact={compact}
        />
      </Field>
      <Field id="filter-tag" label="Labels">
        <MultiSelect
          label="Filtrer par label"
          placeholder="Tous labels"
          options={tagOptions}
          value={filters.eventTags}
          onChange={(eventTags) => updateFilters({ eventTags })}
          maxChips={1}
          compact={compact}
        />
      </Field>
      <Field id="filter-date" label="À partir du">
        <DatePicker
          value={filters.date}
          onChange={(date) => updateFilters({ date })}
          placeholder="Aujourd'hui"
          compact={compact}
        />
      </Field>
      <Field id="filter-leader" label="Encadrant">
        <LeaderInput
          value={filters.leader}
          onChange={(leader) => updateFilters({ leader })}
          compact={compact}
        />
      </Field>
    </div>
  );
  const cancelledSwitch = (
    <Switch
      checked={filters.displayCancelled}
      onChange={(displayCancelled) => updateFilters({ displayCancelled })}
    >
      Afficher les sorties annulées
    </Switch>
  );

  return (
    <div
      className="collectives-list-filters"
      // biome-ignore lint/a11y/useSemanticElements: <search> triggers unrecognized tag warning in React 18 DOM
      role="search"
      aria-label="Filtrer les collectives"
    >
      <div className="collectives-list-filters-primary">
        <MultiSelect
          label="Filtrer par activité"
          placeholder="Toutes activités"
          groups={activityOptions}
          value={filters.activities}
          onChange={(activities) => updateFilters({ activities })}
          compact
        />
        <TextInput
          aria-label="Titre de la collective"
          placeholder="Rechercher par titre…"
          icon={<i className="pi pi-search" />}
          value={filters.title}
          onChange={(title) => updateFilters({ title })}
          clearable
          compact
        />
        <ToggleButton
          icon={<i className="pi pi-sliders-h" />}
          active={advancedIn !== null || advancedCount > 0}
          count={advancedIn ? 0 : advancedCount}
          countLabel="filtre(s) masqué(s) actif(s)"
          aria-expanded={advancedIn !== null}
          aria-controls={advancedIn ? "collectives-advanced-filters" : undefined}
          onClick={toggleAdvanced}
        >
          Filtres avancés
        </ToggleButton>
        <SegmentedControl
          label="Mode d'affichage"
          options={[
            { value: "cards", label: "Cartes", icon: <i className="pi pi-th-large" /> },
            { value: "list", label: "Liste", icon: <i className="pi pi-list" /> },
          ]}
          value={viewMode}
          onChange={onViewModeChange}
        />
      </div>

      {advancedIn !== "page" && advancedCount > 0 && (
        <div className="collectives-list-filters-active">
          <span className="collectives-list-filters-active-label">Filtres actifs :</span>
          {typeOptions
            .filter((option) => filters.eventTypes.includes(option.id))
            .map((option) => (
              <Chip
                key={`type-${option.id}`}
                icon={option.icon}
                onRemove={() =>
                  updateFilters({
                    eventTypes: filters.eventTypes.filter((id) => id !== option.id),
                  })
                }
              >
                {option.name}
              </Chip>
            ))}
          {tagOptions
            .filter((option) => filters.eventTags.includes(option.id))
            .map((option) => (
              <Chip
                key={`tag-${option.id}`}
                icon={option.icon}
                onRemove={() =>
                  updateFilters({ eventTags: filters.eventTags.filter((id) => id !== option.id) })
                }
              >
                {option.name}
              </Chip>
            ))}
          {filters.date && (
            <Chip onRemove={() => updateFilters({ date: null })}>
              {`Depuis : ${filters.date.toLocaleDateString("fr-FR")}`}
            </Chip>
          )}
          {filters.leader && (
            <Chip onRemove={() => updateFilters({ leader: "" })}>
              {`Encadrant : ${filters.leader}`}
            </Chip>
          )}
          {filters.displayCancelled && (
            <Chip onRemove={() => updateFilters({ displayCancelled: false })}>
              Sorties annulées incluses
            </Chip>
          )}
          <ResetButton onClick={resetFilters} />
        </div>
      )}

      {advancedIn === "page" && (
        <div id="collectives-advanced-filters" className="collectives-list-filters-advanced">
          {advancedFields}
          <div className="collectives-list-filters-footer">
            {cancelledSwitch}
            {hasFilters && <ResetButton onClick={resetFilters} />}
          </div>
        </div>
      )}

      {advancedIn === "sheet" && (
        <Sheet
          id="collectives-advanced-filters"
          title="Filtres avancés"
          onClose={() => setAdvancedIn(null)}
          footer={
            <>
              {hasFilters && <ResetButton onClick={resetFilters} />}
              <Button onClick={() => setAdvancedIn(null)}>Voir les sorties</Button>
            </>
          }
        >
          {advancedFields}
          {cancelledSwitch}
        </Sheet>
      )}
    </div>
  );
}
