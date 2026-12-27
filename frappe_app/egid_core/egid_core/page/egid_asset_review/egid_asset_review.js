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
    const lang = frappe.boot.lang === "en" ? "en" : "ar";
    const plotOf = (asset) => window.EGIDPlot.fromAsset(asset, {lang, button: "btn btn-default btn-sm", drawing: true});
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

    function sourceSketch(asset) {
        let points = [];
        try { points = JSON.parse(asset.cad_source_vertices_json || "[]"); } catch (_) { points = []; }
        if (!Array.isArray(points) || points.length < 3 || points.some(p => !Number.isFinite(Number(p.x)) || !Number.isFinite(Number(p.y)))) {
            return '<p class="text-muted small">' + __("No valid CAD source vertices supplied.") + '</p>';
        }
        const sides = points.map((p,i) => {
            const n = points[(i + 1) % points.length];
            return '<span class="label label-default">' + esc(points[i].id || ("P" + (i + 1))) + ' → ' +
                esc(n.id || ("P" + ((i + 1) % points.length + 1))) + ': ' +
                Math.hypot(Number(n.x) - Number(p.x), Number(n.y) - Number(p.y)).toFixed(3) + ' ' +
                esc(asset.cad_source_units || __("drawing units")) + '</span>';
        }).join(" ");
        const plot = plotOf(asset);
        return '<div class="egid-cad-source-sketch">' + (plot && plot.raw ? window.EGIDPlot.html(plot) : window.EGIDPlot.svg(points, {lang, unit: "", draft: true, title: __("Indicative CAD source sketch; not a verified boundary")})) +
            '<div class="small text-muted">' + sides + '</div></div>';
    }

    function calibrationEvidence(asset) {
        if (!asset.cad_transformed_vertices_json) return "";
        let points = [], controls = [], residuals = [];
        try { points = JSON.parse(asset.cad_transformed_vertices_json || "[]"); } catch (_) { points = []; }
        try { controls = JSON.parse(asset.cad_control_points_json || "[]"); } catch (_) { controls = []; }
        try { residuals = JSON.parse(asset.cad_control_residuals_json || "[]"); } catch (_) { residuals = []; }
        if (!Array.isArray(points) || points.length < 3 || points.some(p => !Number.isFinite(Number(p.x)) || !Number.isFinite(Number(p.y)))) {
            return '<div class="alert alert-warning">' + __("Calibration result is incomplete; inspect the server record.") + '</div>';
        }
        const controlRows = controls.map((p,i)=>{
            const residual = Number(residuals[i]);
            return '<tr><td>'+esc(p.id || ("CP"+(i+1)))+'</td><td>'+esc(p.source_x)+', '+esc(p.source_y)+'</td><td>'+esc(p.target_x)+', '+esc(p.target_y)+'</td><td>'+(Number.isFinite(residual)?residual.toFixed(4):"—")+' m</td></tr>';
        }).join("");
        return '<div class="panel panel-success egid-cad-calibration-evidence"><div class="panel-heading"><strong>'+__("Calculated CAD geometry — pending human decision")+'</strong></div><div class="panel-body">' +
            '<p>'+__("Area")+': <b>'+esc(asset.cad_measured_area_sqm)+' m²</b> · '+__("Perimeter")+': <b>'+esc(asset.cad_perimeter_m)+' m</b></p>' +
            '<p>'+__("Target CRS")+': <b>'+esc(asset.cad_target_crs)+'</b> · '+__("Method")+': '+esc(asset.cad_calibration_method)+'</p>' +
            '<p>RMS: <b>'+esc(asset.cad_rms_error_m)+' m</b> · '+__("Maximum residual")+': <b>'+esc(asset.cad_max_residual_m)+' m</b> · '+__("Control points")+': '+esc(asset.cad_control_points_count)+'</p>' +
            window.EGIDPlot.html(plotOf(asset)) +
            '<details><summary>'+__("Control-point residual evidence")+'</summary><div class="table-responsive"><table class="table table-bordered table-condensed"><thead><tr><th>'+__("Point")+'</th><th>'+__("Source CAD X/Y")+'</th><th>'+__("Survey target X/Y")+'</th><th>'+__("Residual")+'</th></tr></thead><tbody>'+controlRows+'</tbody></table></div></details>' +
            '<p class="text-warning small">'+__("Calculation is not approval. Approve only after checking the CAD source, CRS, units, control distribution and residuals.")+'</p></div></div>';
    }

    function openCalibration(asset) {
        const table = (rows, keys) => rows.map((row, index) => [row.id || keys[0] + (index + 1), ...keys.slice(1).map((key) => row[key])].join(", ")).join("\n");
        let saved = [], corners = [];
        try { saved = JSON.parse(asset.cad_control_points_json || "[]"); corners = JSON.parse(asset.cad_source_vertices_json || "[]"); } catch (_) { saved = []; }
        const preview = () => {
            const box = dialog.fields_dict.preview.$wrapper;
            try {
                const found = window.EGIDPlot.readPoints(dialog.get_value("vertices_json"));
                box.html(window.EGIDPlot.svg(found.shapes[0], {lang, unit: "", draft: true}));
            } catch (error) { box.html(dialog.get_value("vertices_json") ? '<p class="text-warning">' + esc(window.EGIDPlot.problem(error, lang)) + "</p>" : ""); }
        };
        // The file is read on this computer only. It is not uploaded or stored.
        const openFile = (target) => {
            const input = $('<input type="file" accept=".dxf,.csv,.txt,.json,.geojson">')[0];
            input.onchange = async () => {
                const file = input.files[0];
                if (!file) return;
                if (file.size > 5 * 1024 * 1024) return frappe.msgprint(__("The file is larger than 5 MB. Export only the plot boundary."));
                const text = await file.text();
                if (target === "control_points_json") return dialog.set_value(target, table(window.EGIDPlot.readControls(text), ["CP", "source_x", "source_y", "target_x", "target_y"]));
                let found;
                try { found = window.EGIDPlot.readPoints(text); }
                catch (error) { return frappe.msgprint(esc(window.EGIDPlot.problem(error, lang))); }
                const use = (points) => dialog.set_value(target, table(points, ["P", "x", "y"])).then(preview);
                if (found.units) dialog.set_value("source_units", found.units);
                if (found.shapes.length === 1) return use(found.shapes[0]);
                const names = found.shapes.slice(0, 20).map((points, index) => `${index + 1}: ${points.length} ${__("points")}`);
                frappe.prompt([{fieldname:"shape",label:__("Boundary"),fieldtype:"Select",options:names,default:names[0],reqd:1,
                    description:__("The drawing has more than one closed boundary, listed from the largest to the smallest.")}],
                    ({shape}) => use(found.shapes[names.indexOf(shape)]), __("Choose the plot boundary"));
            };
            input.click();
        };
        const dialog = new frappe.ui.Dialog({
            title: __("Server-side CAD calibration") + " · " + asset.name,
            size: "large",
            fields: [
                {fieldname:"source_crs",label:__("Source CAD CRS / local grid"),fieldtype:"Data",reqd:1,default:asset.cad_source_crs,
                    description:__("Enter the CRS or explicitly identify the local CAD grid. Do not guess.")},
                {fieldname:"target_crs",label:__("Target projected CRS"),fieldtype:"Autocomplete",reqd:1,default:asset.cad_target_crs,
                    options:[["EPSG:32636","UTM 36N (WGS 84)"],["EPSG:32635","UTM 35N (WGS 84)"],["EPSG:22992","Egypt 1907 / Red Belt"],["EPSG:22991","Egypt 1907 / Blue Belt"],
                        ["EPSG:22993","Egypt 1907 / Purple Belt"],["EPSG:22994","Egypt 1907 / Extended Purple Belt"]].map(([value,description]) => ({value,label:value + " · " + description})),
                    description:__("Must be a projected CRS whose first two axes use metres. Enter an authoritative EPSG or CRS definition.")},
                {fieldname:"source_units",label:__("Original CAD drawing units"),fieldtype:"Select",options:"Meters\nMillimeters\nFeet",reqd:1},
                {fieldname:"read_corners",label:__("Read the boundary from a file"),fieldtype:"Button",click:() => openFile("vertices_json")},
                {fieldname:"vertices_json",label:__("Plot corners"),fieldtype:"Code",reqd:1,default:table(corners, ["P", "x", "y"]),
                    description:__("One corner on each line: name, X, Y, in the order of the boundary. A DXF or CSV file fills this for you.")},
                {fieldname:"preview",fieldtype:"HTML"},
                {fieldname:"read_controls",label:__("Read the control points from a file"),fieldtype:"Button",click:() => openFile("control_points_json")},
                {fieldname:"control_points_json",label:__("Survey control points"),fieldtype:"Code",reqd:1,default:table(saved, ["CP", "source_x", "source_y", "target_x", "target_y"]),
                    description:__("One point on each line: name, drawing X, drawing Y, survey E, survey N. At least four surveyed points spread around the plot. Never use a Google or Apple pin.")}
            ],
            primary_action_label: __("Calculate calibration"),
            primary_action(values) {
                let controls, vertices;
                try {
                    controls = window.EGIDPlot.readControls(values.control_points_json);
                    if (controls.length < 4) throw new Error(__("Enter at least four control points, each with four numbers."));
                    try { vertices = window.EGIDPlot.readPoints(values.vertices_json).shapes[0]; }
                    catch (error) { throw new Error(window.EGIDPlot.problem(error, lang)); }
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
        dialog.fields_dict.vertices_json.df.onchange = preview;
        preview();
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
        // Links the owner sent are evidence to check, so they stay apart from the links made from the recorded coordinates.
        [[asset.google_maps_url, "Google Maps"], [asset.apple_maps_url, "Apple Maps"]].forEach(([value, name]) => {
            const url = mapUrl(value);
            if (url) links.append($('<a class="btn btn-default btn-xs" target="_blank" rel="noopener noreferrer"></a>').attr("href", url).text(__("Submitted link: {0}", [name])), " ");
        });
        links.append(window.EGIDPlot.links(asset.latitude, asset.longitude, title, lang, "btn btn-default btn-xs"));
        node.append(links);
        node.append($(sourceSketch(asset)));
        node.append($(calibrationEvidence(asset)));
        // The map needs its place on the page before it starts.
        setTimeout(() => { const box = node.find("[data-egid-plot]")[0], plot = box && plotOf(asset); if (plot) window.EGIDPlot.mount(box, plot); }, 0);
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

    frappe.require("/assets/egid_core/portal/frontend/egid-plot.js", refresh);
};
