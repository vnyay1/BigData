const read = id => JSON.parse(document.getElementById(id).textContent);
const trend = document.getElementById("trend");
if (trend && window.Chart) {
    new Chart(trend, {type: "bar", data: {labels: read("years"), datasets: [{
        label: "Publications", data: read("counts"), backgroundColor: "#26776b"
    }]}, options: {scales: {y: {beginAtZero: true, ticks: {precision: 0}}}}});
}
const network = document.getElementById("network");
if (network && window.cytoscape) {
    const rawElements = read("elements");
    const nodeIds = new Set(rawElements
        .filter(element => element.data && element.data.id && !element.data.source)
        .map(element => element.data.id));
    const elements = rawElements.filter(element => {
        if (!element.data) return false;
        if (element.data.source || element.data.target) {
            return nodeIds.has(element.data.source) && nodeIds.has(element.data.target);
        }
        return Boolean(element.data.id);
    });
    const isCommunityPage = document.querySelector(".community-layout");
    cytoscape({
        container: network,
        elements,
        layout: {name: isCommunityPage ? "cose" : "cose", animate: false, idealEdgeLength: 85, nodeRepulsion: 6500},
        style: [
            {selector: "node", style: {
                label: "data(name)", "font-size": 9, "text-wrap": "ellipsis", "text-max-width": 95,
                "background-color": n => "hsl(" + (((n.data("community") || 0) * 137) % 360) + ", 56%, 40%)",
                "border-width": 2, "border-color": "#ffffff"
            }},
            {selector: "edge", style: {
                width: "mapData(weight, 1, 10, 1, 5)",
                "line-color": "#b2c9c3", "curve-style": "haystack", opacity: .72,
                "target-arrow-color": "#176b5b", "target-arrow-shape": "triangle"
            }}
        ],
        wheelSensitivity: .18
    });
}
