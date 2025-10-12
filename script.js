const form = document.getElementById("inputForm");
const downloadBtn = document.getElementById("downloadPdf"); // fixed ID

form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const city = document.getElementById("city").value.trim();
    const datetime1 = document.getElementById("datetime1").value;
    const datetime2 = document.getElementById("datetime2").value;
    if (!city || !datetime1 || !datetime2) { alert("Please fill all fields."); return; }

    let data;
    try {
        const res = await fetch("http://127.0.0.1:8000/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ city, datetime1, datetime2 })
        });
        data = await res.json();
        if (data.error) { alert(data.error); return; }
    } catch (err) { alert(`Failed to fetch: ${err}`); return; }

    // -------------------- Update Images --------------------
    document.getElementById("img1").src = data.image1 || "";
    document.getElementById("img2").src = data.image2 || "";
    document.getElementById("overlayImg").src = data.overlay_image || "";

    // -------------------- Update Charts --------------------
    const chartContainer = document.getElementById("chartContainer");
    chartContainer.innerHTML = "<h2>Atmospheric & Economic Parameter Changes</h2>";

    const labelsWithUnits = {
        "temperature":"Temperature (°C)",
        "humidity":"Humidity (%)",
        "air_pressure":"Air Pressure (hPa)",
        "moisture":"Moisture (mm)",
        "land_area_change":"Land Area Change (km²)",
        "GDP":"GDP (USD)",
        "Inflation":"Inflation (%)",
        "Unemployment":"Unemployment (%)",
        "AgriculturePct":"Agricultural Land (%)",
        "ForestPct":"Forest Land (%)",
        "IndustryPctGDP":"Industry (% GDP)",
        "Population":"Population"
    };

    const combinedPrev = {...data.changes.previous, ...(data.changes.economy[0]||{})};
    const combinedAfter = {...data.changes.after, ...(data.changes.economy[0]||{})};

    Object.keys(combinedPrev).forEach((key,index)=>{
        const label = labelsWithUnits[key]||key;
        const beforeVal = combinedPrev[key]?.value??combinedPrev[key];
        const afterVal = combinedAfter[key]?.value??combinedAfter[key];
        if(beforeVal===undefined||afterVal===undefined) return;

        const wrapper = document.createElement("div");
        wrapper.style.flex = "1 1 45%";
        wrapper.style.maxWidth = "600px";
        wrapper.style.minWidth = "300px";
        wrapper.style.height = "400px";
        wrapper.style.marginBottom = "30px";

        const title = document.createElement("h3"); 
        title.innerText = `${label} Comparison`; 
        wrapper.appendChild(title);

        const canvas = document.createElement("canvas"); 
        canvas.id = `chart-${index}`; 
        wrapper.appendChild(canvas); 
        chartContainer.appendChild(wrapper);

        new Chart(canvas.getContext("2d"),{
            type:"bar",
            data:{
                labels:[label],
                datasets:[
                    {label:`Before (${datetime1})`,data:[beforeVal],backgroundColor:"rgba(54,162,235,0.7)"},
                    {label:`After (${datetime2})`,data:[afterVal],backgroundColor:"rgba(255,99,132,0.7)"}
                ]
            },
            options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{position:"top"}}}
        });
    });

    // -------------------- Live Parameter Cards --------------------
    const liveParams = document.getElementById("liveParams");
    liveParams.innerHTML = "";
    Object.entries(data.live_weather||{}).forEach(([key,val])=>{
        const card = document.createElement("div");
        card.classList.add("param-card");
        card.innerHTML = `<b>${labelsWithUnits[key]||key}:</b> ${val?.value??val} (${val?.source??"unknown"})`;
        liveParams.appendChild(card);
    });

    // -------------------- Folium Map --------------------
    const iframe = document.getElementById("paramMap");
    if(data.map_file){ 
        const mapFile = data.map_file.split('/').pop(); 
        iframe.src = `http://127.0.0.1:8000/map/${mapFile}`; 
    } else { 
        iframe.src = ""; 
    }

});

// -------------------- Download PDF --------------------
downloadBtn.addEventListener("click", async () => {
    const { jsPDF } = window.jspdf;
    const doc = new jsPDF("p", "pt", "a4");
    let y = 20;

    // Title
    doc.setFontSize(22); 
    doc.text("City Weather & Satellite Analysis", 40, y); 
    y += 30;

    // Images
    const imgs = ["img1","img2","overlayImg"];
    for(const id of imgs){
        const imgEl = document.getElementById(id);
        if(imgEl.src){
            try{
                doc.addImage(imgEl.src, "PNG", 40, y, 250, 250);
                y += 260;
            } catch(e){ console.log("Image failed to add:", e); }
        }
    }

    // Live Parameters
    const liveParams = document.querySelectorAll("#liveParams .param-card");
    if(liveParams.length){
        doc.setFontSize(16); 
        doc.text("Live Parameters:", 40, y); 
        y+=20;
        liveParams.forEach(card=>{
            const text = card.innerText;
            doc.text(text, 50, y); 
            y+=20;
        });
    }

    // Save PDF
    doc.save("City_Weather_Analysis.pdf");
});
