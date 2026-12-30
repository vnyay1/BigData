const read = id => JSON.parse(document.getElementById(id).textContent);
const trend = document.getElementById("trend");
if (trend && window.Chart) {
    new Chart(trend, {type: "bar", data: {labels: read("years"), datasets: [{
        label: "Publications", data: read("counts"), backgroundColor: "#26776b"
    }]}, options: {scales: {y: {beginAtZero: true, ticks: {precision: 0}}}}});
}
const network = document.getElementById("network");
if (network && window.cytoscape) {
    cytoscape({container: network, elements: read("elements"), layout: {name: "cose", animate: false},
        style: [{selector: "node", style: {label: "data(name)", "font-size": 10,
            "background-color": n => "hsl(" + ((n.data("community") * 137) % 360) + ", 56%, 40%)"}},
            {selector: "edge", style: {width: "mapData(weight, 1, 10, 1, 6)", "line-color": "#b2c9c3"}}]});
}
