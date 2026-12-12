(() => {
  // The November 28 game update changed Three.js's generated export names.
  const november28 = {
    $:'Q', $t:'Qt', B:'z', Ct:'St', D:'E', F:'P', Gt:'Wt', Ir:'Ir', It:'Ft',
    L:'I', Lr:'Lr', Lt:'It', Rr:'Rr', Rt:'Lt', V:'B', Vr:'Vr', X:'Y', Xn:'Yn',
    Yn:'Jn', _:'g', a:'a', cn:'sn', cr:'sr', g:'h', h:'m', i:'i', m:'p',
    mr:'pr', nn:'tn', r:'r', sr:'or', tn:'en', tt:'et', v:'_', x:'b'
  };
  const december5 = {...november28, Ir:'Lr', Lr:'Rr', Rr:'zr', Vr:'Hr'};
  const december10 = {...december5, Ir:'Rr', Lr:'zr', Rr:'Br', Vr:'Ur', Xn:'Xn', Yn:'Yn', cn:'cn', cr:'cr', mr:'mr', sr:'sr'};
  const december12 = {...december10, Ir:'zr', Lr:'Br', Rr:'Vr', Vr:'Wr', cr:'lr', mr:'hr', sr:'cr'};
  const profiles = new Map([
    ['three.core-CxShBFoc.js', november28],
    ['three.core-DfIKOZdP.js', december5],
    ['three.core-D9G7Vk8Z.js', december10],
    ['three.core-CDzm_T94.js', december12]
  ]);
  globalThis.__MINING_LOCAL_THREE_EXPORTS__ = (source, url) => {
    const profile = profiles.get(new URL(url).pathname.split('/').at(-1));
    if (!profile) return source;
    return Object.fromEntries(Object.entries(profile).map(([name, key]) => [name, source[key]]));
  };
})();
