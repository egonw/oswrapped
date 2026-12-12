// The network of the wraps (layouts/_default/network.html), drawn with d3 5.
//
// Every wrap is a dot. Its numbers (layouts/partials/network-data.html) are
// put on a log scale, log(1 + n), and then standardised per number over all
// wraps (z-scores), so that a few very large counts (Wikidata edits) do not
// outweigh the rest. Two wraps are as similar as the cosine of their
// standardised numbers. Every wrap is linked to its k most similar wraps, with
// the smallest k that gives a median of at least 3 links per wrap.
// A dot has the colour of the panel in which the person stands out most from
// the others: the panel of their highest standardised number, among the numbers
// that are not 0 (grey: everything is 0).
(function () {
  var el = document.getElementById("network-data");
  var box = document.getElementById("network");
  if (!el || !box || !window.d3) return;
  var data = JSON.parse(el.textContent);
  var F = data.features, nodes = data.nodes, n = nodes.length;
  var panels = {};
  data.panels.forEach(function (p) { panels[p.key] = p; });
  if (n < 3) {
    box.textContent = "There are not enough wraps yet for a network.";
    return;
  }

  // Standardised numbers, the colour, and the size (the sum of the log numbers).
  var cols = F.map(function (f, j) {
    var xs = nodes.map(function (d) { return Math.log(1 + d.v[j]); });
    var mean = d3.mean(xs), sd = d3.deviation(xs) || 0;
    return xs.map(function (x) { return sd ? (x - mean) / sd : 0; });
  });
  nodes.forEach(function (d, i) {
    d.i = i;
    d.z = F.map(function (f, j) { return cols[j][i]; });
    var best = -Infinity;
    d.panel = null;
    F.forEach(function (f, j) {
      if (d.v[j] > 0 && d.z[j] > best) { best = d.z[j]; d.panel = f.panel; }
    });
    var total = d3.sum(d.v, function (x) { return Math.log(1 + x); });
    d.r = Math.min(24, 6 + total / 2);
  });

  function cosine(a, b) {
    var s = 0, na = 0, nb = 0;
    for (var j = 0; j < a.length; j++) { s += a[j] * b[j]; na += a[j] * a[j]; nb += b[j] * b[j]; }
    return na && nb ? s / Math.sqrt(na * nb) : 0;
  }
  var sim = nodes.map(function (a) { return nodes.map(function (b) { return cosine(a.z, b.z); }); });
  // For every wrap, the others from most to least similar.
  var order = nodes.map(function (a, i) {
    return d3.range(n).filter(function (j) { return j !== i; })
      .sort(function (x, y) { return sim[i][y] - sim[i][x]; });
  });

  function knn(k) {
    var seen = {}, out = [];
    order.forEach(function (others, i) {
      others.slice(0, k).forEach(function (j) {
        var key = Math.min(i, j) + "-" + Math.max(i, j);
        if (!seen[key]) { seen[key] = true; out.push({ source: Math.min(i, j), target: Math.max(i, j), sim: sim[i][j] }); }
      });
    });
    return out;
  }
  function medianDegree(links) {
    var deg = nodes.map(function () { return 0; });
    // Before the layout, the ends of a link are numbers; after it, the wraps themselves.
    links.forEach(function (l) { deg[l.source.i === undefined ? l.source : l.source.i]++;
                                 deg[l.target.i === undefined ? l.target : l.target.i]++; });
    return d3.median(deg);
  }
  var k = 1, links = knn(k);
  while (medianDegree(links) < 3 && k < n - 1) links = knn(++k);
  var neighbours = nodes.map(function () { return []; });
  links.forEach(function (l) { neighbours[l.source].push(l.target); neighbours[l.target].push(l.source); });
  neighbours.forEach(function (list, i) { list.sort(function (x, y) { return sim[i][y] - sim[i][x]; }); });

  // The layout: settled before drawing, so the page does not wobble at first.
  // The forces keep working in their own coordinates; the picture shows them
  // scaled to fill it (sx, sy), fitted once to the settled layout. Dragging a
  // dot sets the forces going again, so the network follows it.
  // Names are not shown, only in the tooltip.
  var W = 960, H = 640, pad = 24;
  var simulation = d3.forceSimulation(nodes)
    .force("link", d3.forceLink(links)
      .distance(function (l) { return 50 + 110 * (1 - Math.max(0, l.sim)); }))
    .force("charge", d3.forceManyBody().strength(-260))
    .force("x", d3.forceX(W / 2).strength(0.05))
    .force("y", d3.forceY(H / 2).strength(0.08))
    .force("collide", d3.forceCollide(function (d) { return d.r + 6; }))
    .stop();
  for (var t = 0; t < 400; t++) simulation.tick();
  var ex = d3.extent(nodes, function (d) { return d.x; }), ey = d3.extent(nodes, function (d) { return d.y; });
  var room = [W - 2 * pad - 2 * 24, H - 2 * pad - 2 * 24];
  var scale = Math.min(room[0] / ((ex[1] - ex[0]) || 1), room[1] / ((ey[1] - ey[0]) || 1));
  var ox = pad + 24 + (room[0] - scale * (ex[1] - ex[0])) / 2, oy = pad + 24 + (room[1] - scale * (ey[1] - ey[0])) / 2;
  function sx(x) { return ox + scale * (x - ex[0]); }
  function sy(y) { return oy + scale * (y - ey[0]); }
  function fromX(x) { return ex[0] + (x - ox) / scale; }
  function fromY(y) { return ey[0] + (y - oy) / scale; }
  // Keep every dot inside the picture.
  function clamp(d) {
    d.x = Math.max(fromX(pad + d.r), Math.min(fromX(W - pad - d.r), d.x));
    d.y = Math.max(fromY(pad + d.r), Math.min(fromY(H - pad - d.r), d.y));
  }

  var svg = d3.select(box).append("svg")
    .attr("viewBox", "0 0 " + W + " " + H)
    .attr("aria-label", "Network of the " + n + " wraps of " + data.year + ", linked by similar numbers");
  var link = svg.append("g").attr("class", "links").selectAll("line").data(links).enter().append("line")
    .attr("stroke-width", function (l) { return 1 + 3 * Math.max(0, l.sim); })
    .attr("stroke-opacity", function (l) { return 0.3 + 0.5 * Math.max(0, l.sim); });
  var node = svg.append("g").attr("class", "nodes").selectAll("a").data(nodes).enter().append("a")
    .attr("class", "node")
    .attr("href", function (d) { return d.url; });
  node.append("circle")
    .attr("r", function (d) { return d.r; })
    .style("fill", function (d) { return d.panel ? "var(--" + panels[d.panel].colour + ")" : "var(--muted)"; });
  node.append("title").text(function (d) {
    var lines = [d.name + (d.panel ? " · " + panels[d.panel].title : "")];
    lines.push("ORCID " + d.orcid);
    lines.push("Most like: " + neighbours[d.i].map(function (j) { return nodes[j].name; }).join(", "));
    return lines.join("\n");
  });

  function draw() {
    link.attr("x1", function (l) { return sx(l.source.x); }).attr("y1", function (l) { return sy(l.source.y); })
        .attr("x2", function (l) { return sx(l.target.x); }).attr("y2", function (l) { return sy(l.target.y); });
    node.attr("transform", function (d) { return "translate(" + sx(d.x) + "," + sy(d.y) + ")"; });
  }
  draw();
  simulation.on("tick", function () { nodes.forEach(clamp); draw(); });

  // Hover or focus: show only the links of that wrap.
  function focus(d) {
    var near = {};
    near[d.i] = true;
    neighbours[d.i].forEach(function (j) { near[j] = true; });
    node.classed("dim", function (o) { return !near[o.i]; });
    link.classed("dim", function (l) { return l.source.i !== d.i && l.target.i !== d.i; });
  }
  function unfocus() { node.classed("dim", false); link.classed("dim", false); }
  node.on("mouseenter", focus).on("focus", focus).on("mouseleave", unfocus).on("blur", unfocus);

  // Dragging holds a dot where the pointer is, and the forces move the rest
  // of the network after it; let go, and the dot takes part again
  // (a drag is not a click: d3 then does not follow the link).
  node.call(d3.drag()
    .subject(function (d) { return { x: sx(d.x), y: sy(d.y) }; })
    .on("start", function (d) {
      if (!d3.event.active) simulation.alphaTarget(0.3).restart();
      d.fx = d.x; d.fy = d.y;
    })
    .on("drag", function (d) {
      var x = Math.max(pad + d.r, Math.min(W - pad - d.r, d3.event.x));
      var y = Math.max(pad + d.r, Math.min(H - pad - d.r, d3.event.y));
      d.fx = fromX(x); d.fy = fromY(y);
    })
    .on("end", function (d) {
      if (!d3.event.active) simulation.alphaTarget(0);
      d.fx = null; d.fy = null;
    }));

  // The legend: how many wraps have each colour; panels without any are left out.
  d3.selectAll("#network-legend li").each(function () {
    var key = this.getAttribute("data-panel");
    var c = nodes.filter(function (d) { return d.panel === key; }).length;
    if (!c) this.hidden = true;
    else this.querySelector(".count").textContent = "(" + c + ")";
  });
  var none = nodes.filter(function (d) { return !d.panel; }).length;
  if (none) {
    var li = document.createElement("li");
    li.innerHTML = '<span class="dot" style="background: var(--muted)"></span>Nothing found yet <span class="count">(' + none + ")</span>";
    document.getElementById("network-legend").appendChild(li);
  }

  var stats = document.getElementById("network-stats");
  if (stats) stats.textContent = "Each of the " + n + " wraps is linked to its " + k + " most similar " +
    (k === 1 ? "wrap" : "wraps") + " (and to those that have it among theirs): " + links.length +
    " links, a median of " + medianDegree(links) + " per wrap.";
})();
