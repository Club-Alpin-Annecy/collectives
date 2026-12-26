import { Skeleton } from "primereact/skeleton";

export function EventListSkeleton() {
  return (
    <div className="event-card event-card--skeleton" aria-hidden="true">
      <div className="event-card-photo">
        <Skeleton width="100%" height="100%" borderRadius="0" />
        <div className="event-card-icons">
          <Skeleton shape="circle" width="40px" height="40px" />
        </div>
      </div>

      <div className="event-card-body">
        <div className="event-card-title">
          <Skeleton width="85%" height="1.2rem" />
        </div>

        <div className="event-card-time">
          <Skeleton width="45%" height="0.85rem" />
        </div>

        <div className="event-card-leader">
          <Skeleton shape="circle" width="24px" height="24px" />
          <Skeleton width="50%" height="0.9rem" />
        </div>

        <div className="event-card-tags">
          <Skeleton width="68px" height="22px" borderRadius="5px" />
          <Skeleton width="56px" height="22px" borderRadius="5px" />
        </div>

        <div className="event-card-footer">
          <Skeleton width="72px" height="0.9rem" />
          <div className="event-card-bar">
            <Skeleton width="100%" height="6px" borderRadius="3px" />
          </div>
          <Skeleton width="30px" height="0.9rem" />
        </div>
      </div>
    </div>
  );
}
