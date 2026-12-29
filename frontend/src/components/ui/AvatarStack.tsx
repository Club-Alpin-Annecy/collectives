import "./ui.scss";

interface AvatarStackProps {
  people: { id: number | string; name: string; avatarUrl: string }[];
  /** Number of dashed placeholders shown for the free places. */
  emptySlots?: number;
  /** Maximum number of avatars shown. */
  max?: number;
}

/** Overlapping avatars followed by dashed placeholders for the free places. */
export function AvatarStack({ people, emptySlots = 0, max = 6 }: AvatarStackProps) {
  return (
    <div className="ui-avatars">
      {people.slice(0, max).map((person) => (
        <img
          key={person.id}
          className="ui-avatars__avatar"
          src={person.avatarUrl}
          alt={person.name}
          title={person.name}
        />
      ))}
      {Array.from({ length: emptySlots }, (_, slot) => (
        // biome-ignore lint/suspicious/noArrayIndexKey: placeholders are identical
        <span key={slot} className="ui-avatars__slot" aria-hidden="true" />
      ))}
    </div>
  );
}
