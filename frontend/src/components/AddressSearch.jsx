import { LocateFixed, Search } from "lucide-react";

export default function AddressSearch({
  query,
  onQueryChange,
  onSearch,
  location,
  busy,
}) {
  return (
    <form className="address-search" onSubmit={onSearch}>
      <label className="field-label" htmlFor="place-search">
        Place
      </label>
      <div className="search-row">
        <div className="search-input-wrap">
          <Search size={18} aria-hidden="true" />
          <input
            id="place-search"
            value={query}
            onChange={(event) => onQueryChange(event.target.value)}
            placeholder="Sterling, MA"
            autoComplete="off"
          />
        </div>
        <button className="primary-button" type="submit" disabled={busy || !query.trim()}>
          <LocateFixed size={18} aria-hidden="true" />
          <span>{busy ? "Searching" : "Find"}</span>
        </button>
      </div>
      {location?.display_name ? (
        <div className="location-line">
          <strong>{location.display_name}</strong>
          <span>
            {location.lat.toFixed(4)}, {location.lon.toFixed(4)}
          </span>
        </div>
      ) : null}
    </form>
  );
}
