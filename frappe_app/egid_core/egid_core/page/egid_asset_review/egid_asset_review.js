frappe.pages["egid-asset-review"].on_page_load = function (wrapper) {
    const page = frappe.ui.make_app_page({
        parent: wrapper,
        title: __("EGID Asset & CAD Review"),
        single_column: true
    });
    const root = $('<div class="egid-asset-review"></div>');
    page.main.append(root);
    const esc = (value) => frappe.utils.escape_html(String(value == null ? "—" : value));
    const api = (method, args) => frappe.call({
        method: "egid_core.api.v1.assets." + method,
        type: method === "list_review_queue" ? "GET" : "POST",
        args: args || {}
    });
    const mapUrl = (value) => {
        try {
            const url = new URL(String(value || ""));
            const hosts = ["maps.google.com", "www.google.com", "maps.apple.com", "maps.app.goo.gl"];
            return url.protocol === "https:" && hosts.includes(url.hostname) ? url.href : "";
        } catch (_) { return ""; }
    };

    page.add_inner_button(__("Refresh queue"), refresh);
    page.add_inner_button(__("Ensure AST-18 reference draft"), ensurePlot18);

    function ensurePlot18() {
        frappe.confirm(
            __("Create or backfill the private AST-18 reference draft? Existing reviewer decisions and non-empty fields are preserved; nothing is verified or published."),
            () => api("create_plot18_reference_draft", {}).then(() => {
                frappe.show_alert({message: __("AST-18 reference draft checked."), indicator: "green"});
                refresh();
            })
        );
    }

    function parseArray(value, label, minimum) {
        let parsed;
        try { parsed = JSON.parse(value || "[]"); }
        catch (_) { frappe.throw(__(label + " must be valid JSON.")); }
        if (!Array.isArray(parsed) || parsed.length < minimum) {
            frappe.throw(__(label + " must contain at least " + minimum + " records."));
        }
        return parsed;
    }

    function sourceSketch(asset) {
        let points = [];
        try { points = JSON.parse(asset.cad_source_vertices_json || "[]"); } catch (_) { points = []; }
        if (!Array.isArray(points) || points.length < 3 || points.some(p => !Number.isFinite(Number(p.x)) || !Number.isFinite(Number(p.y)))) {
            return '<p class="text-muted small">' + __("No valid CAD source vertices supplied.") + '</p>';
        }
        const xs = points.map(p => Number(p.x)), ys = points.map(p => Number(p.y));
        const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
        const scale = Math.min(240 / Math.max(maxX - minX, 0.001), 140 / Math.max(maxY - minY, 0.001));
        const mapped = points.map(p => ({x: 35 + (Number(p.x) - minX) * scale, y: 15 + (maxY - Number(p.y)) * scale}));
        const path = mapped.map((p,i) => (i ? "L" : "M") + p.x.toFixed(2) + "," + p.y.toFixed(2)).join(" ") + " Z";
        const labels = mapped.map((p,i) => '<circle cx="' + p.x + '" cy="' + p.y + '" r="3" fill="#bd9650"/><text x="' + (p.x + 5) + '" y="' + (p.y - 5) + '" font-size="10" fill="currentColor">' + esc(points[i].id || ("P" + (i + 1))) + '</text>').join("");
        const sides = points.map((p,i) => {
            const n = points[(i + 1) % points.length];
            return '<span class="label label-default">' + esc(points[i].id || ("P" + (i + 1))) + ' → ' +
                esc(n.id || ("P" + ((i + 1) % points.length + 1))) + ': ' +
                Math.hypot(Number(n.x) - Number(p.x), Number(n.y) - Number(p.y)).toFixed(3) + ' ' +
                esc(asset.cad_source_units || __("drawing units")) + '</span>';
        }).join(" ");
        return '<div class="egid-cad-source-sketch"><svg viewBox="0 0 320 180" role="img" aria-label="' +
            esc(__("Indicative CAD source sketch; not a verified boundary")) +
            '" style="width:100%;max-height:210px;border:1px dashed var(--border-color);border-radius:8px;background:var(--card-bg)">' +
            '<path d="' + path + ' Z" fill="rgba(189,150,80,.08)" stroke="#bd9650" stroke-width="2" stroke-dasharray="6 4"/>' +
            labels + '</svg><div class="small text-muted">' + sides + '</div></div>';
    }

    function calibrationEvidence(asset) {
        if (!asset.cad_transformed_vertices_json) return "";
        let points = [], controls = [], residuals = [], mapPoints = [];
        try { points = JSON.parse(asset.cad_transformed_vertices_json || "[]"); } catch (_) { points = []; }
        try { controls = JSON.parse(asset.cad_control_points_json || "[]"); } catch (_) { controls = []; }
        try { residuals = JSON.parse(asset.cad_control_residuals_json || "[]"); } catch (_) { residuals = []; }
        try { mapPoints = JSON.parse(asset.cad_map_vertices_json || "[]"); } catch (_) { mapPoints = []; }
        if (!Array.isArray(points) || points.length < 3 || points.some(p => !Number.isFinite(Number(p.x)) || !Number.isFinite(Number(p.y)))) {
            return '<div class="alert alert-warning">' + __("Calibration result is incomplete; inspect the server record.") + '</div>';
        }
        const xs = points.map(p => Number(p.x)), ys = points.map(p => Number(p.y));
        const minX = Math.min(...xs), maxX = Math.max(...xs), minY = Math.min(...ys), maxY = Math.max(...ys);
        const scale = Math.min(240 / Math.max(maxX-minX,0.001),140 / Math.max(maxY-minY,0.001));
        const mapped = points.map(p => ({x:35+(Number(p.x)-minX)*scale,y:15+(maxY-Number(p.y))*scale}));
        const path = mapped.map((p,i)=>(i?"L":"M")+p.x.toFixed(2)+","+p.y.toFixed(2)).join(" ")+" Z";
        const labels = mapped.map((p,i)=>'<circle cx="'+p.x+'" cy="'+p.y+'" r="3" fill="#16a34a"/><text x="'+(p.x+5)+'" y="'+(p.y-5)+'" font-size="10" fill="currentColor">P'+(i+1)+'</text>').join("");
        const sides = points.map((p,i)=>{
            const n=points[(i+1)%points.length];
            return '<span class="label label-success">P'+(i+1)+' → P'+(((i+1)%points.length)+1)+': '+Math.hypot(Number(n.x)-Number(p.x),Number(n.y)-Number(p.y)).toFixed(3)+' m</span>';
        }).join(" ");
        const controlRows = controls.map((p,i)=>{
            const residual = Number(residuals[i]);
            return '<tr><td>'+esc(p.id || ("CP"+(i+1)))+'</td><td>'+esc(p.source_x)+', '+esc(p.source_y)+'</td><td>'+esc(p.target_x)+', '+esc(p.target_y)+'</td><td>'+(Number.isFinite(residual)?residual.toFixed(4):"—")+' m</td></tr>';
        }).join("");
        const wgsRows = mapPoints.map((p,i)=>'<span>P'+(i+1)+': '+esc(p.latitude)+', '+esc(p.longitude)+'</span>').join("");
        return '<div class="panel panel-success egid-cad-calibration-evidence"><div class="panel-heading"><strong>'+__("Calculated CAD geometry — pending human decision")+'</strong></div><div class="panel-body">' +
            '<p>'+__("Area")+': <b>'+esc(asset.cad_measured_area_sqm)+' m²</b> · '+__("Perimeter")+': <b>'+esc(asset.cad_perimeter_m)+' m</b></p>' +
            '<p>'+__("Target CRS")+': <b>'+esc(asset.cad_target_crs)+'</b> · '+__("Method")+': '+esc(asset.cad_calibration_method)+'</p>' +
            '<p>RMS: <b>'+esc(asset.cad_rms_error_m)+' m</b> · '+__("Maximum residual")+': <b>'+esc(asset.cad_max_residual_m)+' m</b> · '+__("Control points")+': '+esc(asset.cad_control_points_count)+'</p>' +
            '<svg viewBox="0 0 320 180" role="img" aria-label="'+esc(__("Transformed parcel geometry preview"))+'" style="width:100%;max-height:210px;border:1px solid var(--border-color);border-radius:8px;background:var(--card-bg)"><path d="'+path+'" fill="rgba(22,163,74,.10)" stroke="#16a34a" stroke-width="2"/>'+labels+'</svg>' +
            '<div class="small text-muted">'+sides+'</div>' +
            '<details><summary>'+__("Control-point residual evidence")+'</summary><div class="table-responsive"><table class="table table-bordered table-condensed"><thead><tr><th>'+__("Point")+'</th><th>'+__("Source CAD X/Y")+'</th><th>'+__("Survey target X/Y")+'</th><th>'+__("Residual")+'</th></tr></thead><tbody>'+controlRows+'</tbody></table></div></details>' +
            (wgsRows ? '<details><summary>'+__("Transformed WGS84 vertices")+'</summary><div class="small">'+wgsRows+'</div></details>' : '') +
            '<p class="text-warning small">'+__("Calculation is not approval. Approve only after checking the CAD source, CRS, units, control distribution and residuals.")+'</p></div></div>';
    }

    function openCalibration(asset) {
        const blankControls = [
            {id:"CP1",source_x:null,source_y:null,target_x:null,target_y:null},
            {id:"CP2",source_x:null,source_y:null,target_x:null,target_y:null},
            {id:"CP3",source_x:null,source_y:null,target_x:null,target_y:null},
            {id:"CP4",source_x:null,source_y:null,target_x:null,target_y:null}
        ];
        const dialog = new frappe.ui.Dialog({
            title: __("Server-side CAD calibration · ") + asset.name,
            size: "large",
            fields: [
                {fieldname:"source_crs",label:__("Source CAD CRS / local grid"),fieldtype:"Data",reqd:1,
                    description:__("Enter the CRS or explicitly identify the local CAD grid. Do not guess.")},
                {fieldname:"target_crs",label:__("Target projected CRS"),fieldtype:"Data",reqd:1,
                    description:__("Must be a projected CRS whose first two axes use metres. Enter an authoritative EPSG or CRS definition.")},
                {fieldname:"source_units",label:__("Original CAD drawing units"),fieldtype:"Select",options:"Meters\nMillimeters\nFeet",reqd:1},
                {fieldname:"control_points_json",label:__("Survey control-point pairs (JSON)"),fieldtype:"Code",options:"JSON",
                    default:JSON.stringify(blankControls,null,2),reqd:1,
                    description:__("At least four well-distributed, independently surveyed control pairs. Each row needs id, source_x, source_y, target_x and target_y. Do not use the Google/Apple pin as a control point.")},
                {fieldname:"vertices_json",label:__("CAD parcel vertices (JSON)"),fieldtype:"Code",options:"JSON",
                    default:asset.cad_source_vertices_json || "[]",reqd:1,
                    description:__("Use the CAD source vertex list P1–P4 from the supplied drawing. Confirm units and point order before submitting.")}
            ],
            primary_action_label: __("Calculate calibration"),
            primary_action(values) {
                let controls, vertices;
                try {
                    controls = parseArray(values.control_points_json, "Control points", 4);
                    vertices = parseArray(values.vertices_json, "CAD vertices", 3);
                    controls.forEach((point, index) => {
                        ["source_x","source_y","target_x","target_y"].forEach(key => {
                            if (!Number.isFinite(Number(point[key])) || point[key] === null || point[key] === "") {
                                throw new Error("Control point " + (index + 1) + " is missing " + key);
                            }
                        });
                    });
                    vertices.forEach((point,index) => {
                        if (!Number.isFinite(Number(point.x)) || !Number.isFinite(Number(point.y))) {
                            throw new Error("CAD vertex " + (index + 1) + " is missing x/y");
                        }
                    });
                } catch (error) {
                    frappe.msgprint({title:__("Calibration input error"),message:esc(error.message),indicator:"red"});
                    return;
                }
                dialog.disable_primary_action();
                api("calculate_asset_cad_calibration", {
                    asset_name:asset.name,
                    source_crs:values.source_crs,
                    target_crs:values.target_crs,
                    source_units:values.source_units,
                    control_points_json:JSON.stringify(controls),
                    vertices_json:JSON.stringify(vertices)
                }).then(response => {
                    const result = response.message || response;
                    dialog.hide();
                    frappe.msgprint({
                        title:__("Calibration calculated — review required"),
                        indicator:"orange",
                        message:
                            "<p>" + __("Control points") + ": <b>" + esc(result.control_points_count) + "</b></p>" +
                            "<p>RMS: <b>" + esc(result.rms_error_m) + " m</b> · " + __("Maximum residual") + ": <b>" + esc(result.max_residual_m) + " m</b></p>" +
                            "<p>" + __("Area") + ": <b>" + esc(result.area_sqm) + " m²</b> · " + __("Perimeter") + ": <b>" + esc(result.perimeter_m) + " m</b></p>" +
                            '<div class="alert alert-warning">' + esc(result.note || __("This result is not approved or published.")) + "</div>"
                    });
                    refresh();
                }).catch(() => dialog.enable_primary_action());
            }
        });
        dialog.show();
    }

    function decideBoundary(asset, decision) {
        frappe.prompt([
            {fieldname:"note",label:__("Review evidence and decision rationale"),fieldtype:"Small Text",reqd:1}
        ], values => {
            api("review_asset_cad_boundary", {
                asset_name:asset.name,
                decision:decision,
                note:values.note
            }).then(() => {
                frappe.show_alert({message:decision === "Approved" ? __("CAD boundary approved") : __("CAD boundary rejected"),indicator:decision === "Approved" ? "green" : "orange"});
                refresh();
            });
        }, decision === "Approved" ? __("Approve CAD boundary") : __("Reject CAD boundary"), __("Record human review"));
    }

    function card(asset) {
        const node = $('<article class="panel panel-default egid-asset-review-card"></article>');
        const title = asset.title_ar || asset.asset_title || asset.name;
        node.append($("<h4></h4>").text(title));
        node.append($("<p class='text-muted'></p>").text([asset.city,asset.industrial_zone,asset.asset_type].filter(Boolean).join(" · ")));
        node.append($("<div class='small'></div>").text(__("Reference pin") + ": " +
            (asset.latitude != null && asset.longitude != null ? asset.latitude + ", " + asset.longitude : __("Not provided")) +
            " · " + __("Coordinate status") + ": " + (asset.coordinate_status || __("Not reviewed"))));
        const links = $('<div class="egid-review-links"></div>');
        const google = mapUrl(asset.google_maps_url), apple = mapUrl(asset.apple_maps_url);
        if (google) links.append($('<a target="_blank" rel="noopener noreferrer"></a>').attr("href",google).text("Google Maps"));
        if (apple) links.append($('<a target="_blank" rel="noopener noreferrer"></a>').attr("href",apple).text("Apple Maps"));
        node.append(links);
        node.append($(sourceSketch(asset)));
        node.append($(calibrationEvidence(asset)));
        const evidence = $('<div class="small text-muted"></div>').text(
            __("Source CRS") + ": " + (asset.cad_source_crs || __("Unknown")) +
            " · " + __("Units") + ": " + (asset.cad_source_units || __("Unknown")) +
            " · " + __("Calibration") + ": " + (asset.cad_calibration_status || __("Not started")) +
            " · " + __("Boundary") + ": " + (asset.cad_boundary_review_status || __("Not submitted"))
        );
        node.append(evidence);
        const actions = $('<div class="egid-review-actions"></div>');
        actions.append($('<button class="btn btn-primary btn-sm"></button>').text(__("Calibrate CAD")).on("click",() => openCalibration(asset)));
        if (asset.cad_calibration_status === "Calculated - Pending Review") {
            actions.append($('<button class="btn btn-success btn-sm"></button>').text(__("Approve boundary")).on("click",() => decideBoundary(asset,"Approved")));
            actions.append($('<button class="btn btn-default btn-sm"></button>').text(__("Reject boundary")).on("click",() => decideBoundary(asset,"Rejected")));
        }
        node.append(actions);
        return node;
    }

    function refresh() {
        root.html('<div class="text-muted">' + __("Loading pending industrial assets…") + '</div>');
        api("list_review_queue", {start:0,page_length:50,verification_status:"Pending Review"}).then(response => {
            const items = (response.message || response).items || [];
            root.empty();
            root.append($('<div class="alert alert-info"></div>').text(
                __("Only unpublished assets in the EGID review queue are shown. CAD calculations are server-side; boundary approval is a separate human action. Publishing remains a separate gate.")
            ));
            if (!items.length) {
                root.append($('<div class="text-muted"></div>').text(__("No pending unpublished assets.")));
                return;
            }
            items.forEach(asset => root.append(card(asset)));
        }).catch(() => {
            root.html('<div class="alert alert-danger">' + __("Unable to load the reviewer queue. Check your EGID Verification Officer role.") + '</div>');
        });
    }

    refresh();
};
