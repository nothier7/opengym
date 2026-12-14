// Seat 3 screens. Seat 5 registers the routes, for example:
//   /gyms/:gymId/reviews  → <GymReviews gymId={Number(gymId)} />
//   /gyms/:gymId/report   → <ReportProblemForm gymId={Number(gymId)} />
//   /me/requests          → <MyRequests />
export { default as GymReviews } from "./GymReviews.jsx";
export { default as ReportProblemForm } from "./ReportProblemForm.jsx";
export { default as MyRequests } from "./MyRequests.jsx";
export { default as RecentReviews } from "./RecentReviews.jsx";
export { ReportsLink } from "./ReportsLink.jsx";
