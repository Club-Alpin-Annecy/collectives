import { searchLeaders } from "@/api/events";
import "@/components/ui/datepicker.scss";
import { FilterDropdownSelect } from "@/components/FilterDropdownSelect";
import { EventListActivityFilter } from "@/islands/EventList/EventListActivityFilter";
import type { ActivityGroup, EventFiltersState, NamedOption } from "@/types/event";
import { AutoComplete, type AutoCompleteCompleteEvent } from "primereact/autocomplete";
import { Calendar } from "primereact/calendar";
import { Chip } from "primereact/chip";
import { useMemo, useState } from "react";

const isSet = (value: unknown): boolean =>
  Array.isArray(value) ? value.length > 0 : Boolean(value);

export function pruneUnknownOptions(
  selected: string[] | undefined,
  options: NamedOption[],
): string[] {
  return (selected || []).filter((id) => options.some((option) => option.id === id));
}

export interface EventListFiltersProps {
  filters: EventFiltersState;
  activityGroups: ActivityGroup[];
  eventTypes: NamedOption[];
  eventTags: NamedOption[];
  onFiltersChange: (next: EventFiltersState) => void;
}

export function EventListFilters({
  filters,
  activityGroups,
  eventTypes,
  eventTags,
  onFiltersChange,
}: EventListFiltersProps) {
  const [leaderSuggestions, setLeaderSuggestions] = useState<string[]>([]);
  const [displayMoreFilters, setDisplayMoreFilters] = useState<boolean>(false);

  const advancedFilterCount = useMemo(() => {
    const advancedValues = [
      filters.eventTypes,
      filters.eventTags,
      filters.date,
      filters.leader,
      filters.displayCancelled,
    ];
    return advancedValues.filter(isSet).length;
  }, [
    filters.date,
    filters.displayCancelled,
    filters.eventTags,
    filters.eventTypes,
    filters.leader,
  ]);

  const activeFilterCount = useMemo(() => {
    const filterValues = [
      filters.activities,
      filters.title,
      filters.eventTypes,
      filters.eventTags,
      filters.date,
      filters.leader,
      filters.displayCancelled,
    ];
    return filterValues.filter(isSet).length;
  }, [
    filters.activities,
    filters.date,
    filters.displayCancelled,
    filters.eventTags,
    filters.eventTypes,
    filters.leader,
    filters.title,
  ]);

  const selectedTypeOptions = useMemo(
    () => eventTypes.filter((opt) => filters.eventTypes.includes(opt.id)),
    [eventTypes, filters.eventTypes],
  );

  const selectedTagOptions = useMemo(
    () => eventTags.filter((opt) => filters.eventTags.includes(opt.id)),
    [eventTags, filters.eventTags],
  );

  const updateFilters = (patch: Partial<EventFiltersState>) => {
    onFiltersChange({
      ...filters,
      ...patch,
    });
  };

  const resetFilters = () => {
    onFiltersChange({
      activities: [],
      eventTypes: [],
      eventTags: [],
      date: null,
      title: "",
      leader: "",
      displayCancelled: false,
    });
  };

  const handleLeaderComplete = async (event: AutoCompleteCompleteEvent) => {
    if (!event.query) {
      return;
    }
    const results = await searchLeaders(event.query);
    setLeaderSuggestions(results.map((item) => item.full_name));
  };

  return (
    <div
      className="collectives-list-filters"
      // biome-ignore lint/a11y/useSemanticElements: <search> triggers unrecognized tag warning in React 18 DOM
      role="search"
      aria-label="Filtrer les collectives"
    >
      <div className="collectives-list-filters-primary">
        <EventListActivityFilter
          groups={activityGroups}
          value={filters.activities}
          onChange={(activities) => updateFilters({ activities })}
        />

        <label className="borders collectives-list-filters-search" htmlFor="filter-title">
          <i className="pi pi-search" />
          <span className="visually-hidden">Titre de la collective</span>
          <input
            id="filter-title"
            type="text"
            value={filters.title}
            onChange={(e) => updateFilters({ title: e.target.value })}
            placeholder="Rechercher par titre…"
          />
          {filters.title && (
            <button
              type="button"
              className="input-clear-btn"
              aria-label="Effacer le titre"
              onClick={(e) => {
                e.preventDefault();
                updateFilters({ title: "" });
              }}
            >
              <i className="pi pi-times" />
            </button>
          )}
        </label>

        <button
          type="button"
          className={`toggle-button collectives-list-filters-toggle-label${
            displayMoreFilters || advancedFilterCount > 0 ? " enabled" : ""
          }`}
          onClick={() => setDisplayMoreFilters((prev) => !prev)}
          aria-expanded={displayMoreFilters}
          aria-controls="collectives-advanced-filters"
        >
          <i className="pi pi-sliders-h" />
          <span>Filtres avancés</span>
          {!displayMoreFilters && advancedFilterCount > 0 && (
            <span className="filter-badge">
              {advancedFilterCount}
              <span className="visually-hidden"> filtre(s) masqué(s) actif(s)</span>
            </span>
          )}
        </button>
      </div>

      {!displayMoreFilters && advancedFilterCount > 0 && (
        <div className="collectives-list-filters-active-chips" aria-label="Filtres actifs">
          <span className="active-chips-label">Filtres actifs :</span>
          {selectedTypeOptions.map((opt) => (
            <Chip
              key={`type-${opt.id}`}
              className="active-filter-chip"
              label={opt.name}
              image={`/static/caf/icon/${opt.id}.svg`}
              removable
              onRemove={() => {
                updateFilters({
                  eventTypes: filters.eventTypes.filter((id) => id !== opt.id),
                });
                return false;
              }}
            />
          ))}
          {selectedTagOptions.map((opt) => (
            <Chip
              key={`tag-${opt.id}`}
              className="active-filter-chip"
              label={opt.name}
              image={`/static/caf/icon/${opt.id}.svg`}
              removable
              onRemove={() => {
                updateFilters({
                  eventTags: filters.eventTags.filter((id) => id !== opt.id),
                });
                return false;
              }}
            />
          ))}
          {filters.date && (
            <Chip
              className="active-filter-chip"
              label={`Depuis : ${filters.date.toLocaleDateString("fr-FR")}`}
              removable
              onRemove={() => {
                updateFilters({ date: null });
                return false;
              }}
            />
          )}
          {filters.leader && (
            <Chip
              className="active-filter-chip"
              label={`Encadrant : ${filters.leader}`}
              removable
              onRemove={() => {
                updateFilters({ leader: "" });
                return false;
              }}
            />
          )}
          {filters.displayCancelled && (
            <Chip
              className="active-filter-chip"
              label="Sorties annulées incluses"
              removable
              onRemove={() => {
                updateFilters({ displayCancelled: false });
                return false;
              }}
            />
          )}
          <button type="button" className="drawer-reset-btn reset-filters" onClick={resetFilters}>
            <i className="pi pi-times" />
            <span>Tout effacer</span>
            <span className="visually-hidden"> les filtres</span>
          </button>
        </div>
      )}

      {displayMoreFilters && (
        <div id="collectives-advanced-filters" className="collectives-list-filters-drawer">
          <div className="collectives-list-filters-grid">
            <div className="filter-field">
              <span className="filter-field-label">Type d&apos;événement</span>
              <FilterDropdownSelect
                id="filter-type"
                className="select-type"
                placeholder="Tous types"
                ariaLabel="Filtrer par type d'événement"
                options={eventTypes}
                value={filters.eventTypes}
                onChange={(eventTypes) => updateFilters({ eventTypes })}
                getIconUrl={(item) => `/static/caf/icon/${item.id}.svg`}
              />
            </div>

            <div className="filter-field">
              <span className="filter-field-label">Labels</span>
              <FilterDropdownSelect
                id="filter-tag"
                className="select-tag"
                placeholder="Tous labels"
                ariaLabel="Filtrer par label"
                options={eventTags}
                value={filters.eventTags}
                onChange={(eventTags) => updateFilters({ eventTags })}
                getIconUrl={(item) => `/static/caf/icon/${item.id}.svg`}
              />
            </div>

            <div className="filter-field">
              <label className="filter-field-label" htmlFor="filter-date">
                À partir du
              </label>
              <div className="drawer-input-box">
                <i className="pi pi-calendar" />
                <Calendar
                  inputId="filter-date"
                  dateFormat="dd/mm/yy"
                  value={filters.date}
                  onChange={(e) => updateFilters({ date: e.value ?? null })}
                  placeholder="Aujourd'hui"
                  appendTo={() => document.body}
                  panelClassName="ui-datepicker__panel"
                  showButtonBar
                />
              </div>
            </div>

            <div className="filter-field">
              <label className="filter-field-label" htmlFor="filter-leader">
                Encadrant
              </label>
              <div className="drawer-input-box drawer-autocomplete-box">
                <i className="pi pi-user" />
                <AutoComplete
                  inputId="filter-leader"
                  value={filters.leader}
                  suggestions={leaderSuggestions}
                  completeMethod={handleLeaderComplete}
                  onChange={(e) => updateFilters({ leader: e.value || "" })}
                  placeholder="Nom de l'encadrant"
                  aria-label="Rechercher un encadrant"
                  appendTo={() => document.body}
                />
              </div>
            </div>
          </div>

          <div className="collectives-list-filters-drawer-footer">
            <button
              type="button"
              id="cancelled"
              role="switch"
              aria-checked={filters.displayCancelled}
              className={`cancelled-switch-btn${filters.displayCancelled ? " is-checked" : ""}`}
              onClick={() => updateFilters({ displayCancelled: !filters.displayCancelled })}
            >
              <span className="cancelled-switch-track" aria-hidden="true">
                <span className="cancelled-switch-thumb" />
              </span>
              <span className="cancelled-switch-label">Afficher les sorties annulées</span>
            </button>

            {activeFilterCount > 0 && (
              <button
                type="button"
                className="drawer-reset-btn reset-filters"
                onClick={resetFilters}
              >
                <i className="pi pi-times" />
                <span>Tout effacer</span>
                <span className="visually-hidden"> les filtres</span>
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
