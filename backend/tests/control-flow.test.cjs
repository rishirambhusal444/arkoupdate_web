// Run with node --test backend/tests/control-flow.test.cjs. No live accounts or device permissions needed.
const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const source = fs.readFileSync(path.join(__dirname, '../control/control.js'), 'utf8');
function room(role) {
  const fields = {};
  const element = {addEventListener() {}};
  const ctx = vm.createContext({
    document: {...element, querySelector: id => fields[id] ?? element},
    navigator: {}, fields, role
  });
  vm.runInContext(source.replace('\nstartControl();', '\n') + '\nidentity = {role};', ctx);
  return ctx;
}
function composer(ctx) {
  const form = {
    isConnected: true, elements: {scope: {value: 'local'}, body: {}},
    querySelector: key => ctx.fields[key] ??= {}
  };
  ctx.setupComposer(form);
  return form;
}

test('Authors get the correct story and notice buttons for their coverage', () => {
  for (const role of ['contributor','reporter','editor','senior_editor']) {
    const ctx = room(role);
    const editor = role.endsWith('editor'), senior = role === 'senior_editor';
    const form = composer(ctx);
    assert.doesNotMatch(ctx.write(), /name="(lat|lon|district|ward|municipality)"/);
    assert.equal(ctx.fields['[data-dispatch]'].value, editor ? 'publish' : 'submit');
    form.point = {lat: 27, lon: 84};
    form.elements.scope.value = 'national';
    form.elements.scope.onchange();
    assert.equal(form.point, null);
    assert.equal(ctx.fields['[data-dispatch]'].value, senior ? 'publish' : 'submit');
    const desk = ctx.noticeDesk({sources: [{level:'District',url:'https://example.org'}], items:[]});
    assert.equal(desk.split('id="noticeImport"')[0].includes('Publish notice'), editor);
    for (const level of ['District','Federal']) {
      ctx.fields['#noticeImport'] = {elements:{source:{selectedOptions:[{dataset:{level}}]}}};
      const button = ctx.fields['#officialSubmit'] = {};
      ctx.setOfficialAction();
      assert.equal(button.value, (level === 'Federal' ? senior : editor) ? 'publish' : 'submit');
    }
  }
});

test('Location requires a deliberate request, drops stale points and rounds before lookup', async () => {
  const ctx = room('contributor');
  const form = composer(ctx);
  const gps = ctx.fields['[data-gps]'];
  assert.equal(form.point, null);
  ctx.navigator.geolocation = {getCurrentPosition: (_, deny) => deny()};
  gps.onclick();
  assert.equal(form.point, null);
  assert.match(ctx.fields['[data-geo]'].textContent, /Allow location/);
  let request;
  ctx.navigator.geolocation.getCurrentPosition = (done) => {
    request = done({coords:{latitude:27.71717,longitude:85.32396}});
  };
  ctx.api = async (url, method, point) => {
    assert.equal(url, '/newsroom/location');
    assert.equal(method, 'POST');
    return {...point,district:'Kathmandu',province:'Bagmati'};
  };
  gps.onclick();
  await request;
  assert.deepEqual({...form.point}, {lat:27.717,lon:85.324});
  assert.match(ctx.fields['[data-geo]'].textContent, /Kathmandu/);
  gps.onclick();
  form.elements.scope.value = 'international';
  form.elements.scope.onchange();
  await request;
  assert.equal(form.point, null);
});

test('Direct publication and the independent review form stay separate', () => {
  const ctx = room('editor');
  const other = {id:'123',scope:'local',district:'Baglung'};
  assert.match(ctx.reviewActions(other,false), /Approve and publish/);
  const own = ctx.reviewActions({...other,own:true},false);
  assert.match(own,/Publish now/);
  assert.doesNotMatch(own,/Approve and publish|Decline/);
  assert.doesNotMatch(ctx.reviewActions({own:true,level:'Federal'},true), /Publish now/);
  assert.doesNotMatch(ctx.savedStoryActions({...other,status:'draft'}), /Publish now/);
});
