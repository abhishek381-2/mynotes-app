import http from 'k6/http';
import { sleep, check } from 'k6';

export const options = {
  stages: [
    { duration: '30s', target: 20 },   // ramp up to 20 virtual users
    { duration: '3m',  target: 20 },   // hold: HPA should scale out here
    { duration: '30s', target: 0 },    // ramp down
  ],
};

const BASE = __ENV.BASE_URL || 'http://notes.localhost';

export default function () {
  const res = http.get(`${BASE}/api/notes`);
  check(res, { 'status is 200': (r) => r.status === 200 });
  sleep(0.1);
}
