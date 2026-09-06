const STORAGE_KEY = "hpip-user-id";

// Matches DEMO_USER_ID in backend/app/seed.py. The backend auto-seeds
// sample data for this id when it isn't backed by a real MongoDB, so a
// fresh browser sees populated dashboard tabs immediately instead of an
// empty state. Real multi-user auth (see README "Possible next steps")
// would replace this per-browser id entirely.
const DEFAULT_DEMO_USER_ID = "demo-user-001";

export function getUserId() {
  let id = localStorage.getItem(STORAGE_KEY);
  if (!id) {
    id = DEFAULT_DEMO_USER_ID;
    localStorage.setItem(STORAGE_KEY, id);
  }
  return id;
}
