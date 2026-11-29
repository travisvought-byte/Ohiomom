// Reality Check (assets/trivia.js): the counting behind the game, with no page. Which day's five a calendar day plays,
// the streak, the score, the line to share and what the browser keeps. tests/trivia.cjs plays the page itself.
// Run: node tests/trivia-logic.cjs
const assert = require('node:assert/strict');
const rc = require('../assets/trivia.js');

// Days since 1 January 1970 on the visitor's own calendar, whatever the hour.
assert.equal(rc.calendarDay(new Date(2027, 2, 1, 0, 5)), rc.calendarDay(new Date(2027, 2, 1, 23, 55)));
assert.equal(rc.calendarDay(new Date(2027, 2, 2, 9)) - rc.calendarDay(new Date(2027, 2, 1, 9)), 1);
assert.equal(rc.calendarDay(new Date(1970, 0, 2, 12)), 1);

// Day 1 is the start; before it, day 1 plays; after the last set, the first comes back and the number keeps counting.
const data = { start: 100, days: [[], [], []] };
assert.deepEqual(rc.pick(data, 100), { number: 1, set: 0 });
assert.deepEqual(rc.pick(data, 102), { number: 3, set: 2 });
assert.deepEqual(rc.pick(data, 103), { number: 4, set: 0 });
assert.deepEqual(rc.pick(data, 90), { number: 1, set: 0 });

// Whatever the browser kept, the game still starts.
for (const junk of [null, '', 'not json', '[]', '{"r":null}', '42']) assert.deepEqual(rc.parse(junk), { r: {} });
assert.deepEqual(rc.parse('{"r":{"5":"10101"}}'), { r: { 5: '10101' } });

// Days in a row with all five answered: from today once it is done, from yesterday before.
const r = { 7: '11111', 8: '00000', 9: '10101', 10: '110' };
assert.equal(rc.streak(r, 9), 3);
assert.equal(rc.streak(r, 10), 3, 'today is not finished, so the streak runs to yesterday');
assert.equal(rc.streak(r, 12), 0, 'a missed day ends it');
assert.equal(rc.streak({}, 9), 0);

// The score and the line to share: the day, the score and a mark a question, no answers.
assert.equal(rc.score('10110'), 3);
assert.equal(rc.shareText(12, '10110', 'https://www.yogamomtalk.com/trivia.html'),
  'Reality Check, day 12: 3/5\n✅❌✅✅❌\nhttps://www.yogamomtalk.com/trivia.html');

// It keeps about a year of days, dropping the oldest.
const many = {};
for (let i = 0; i < 450; i++) many[1000 + i] = '11111';
rc.trim(many);
assert.equal(Object.keys(many).length, 400);
assert(!(1000 in many) && 1449 in many);
assert.equal(rc.KEY, 'ymt.rc');

console.log('trivia-logic: ok');
