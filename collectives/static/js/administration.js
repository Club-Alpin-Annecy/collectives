
// Actions offered on each user, in display order. An action whose URI the API
// does not send (Loxya on deployments that disable it) is not shown.
const USER_ACTIONS = [
    {field: 'roles_uri', icon: 'md-ribbon', label: 'Rôles'},
    {field: 'badges_uri', icon: 'md-pricetags-outline', label: 'Badges'},
    {field: 'loxya_sync_uri', icon: 'refresh', label: 'Synchroniser avec Loxya', method: 'POST'},
    {field: 'manage_uri', icon: 'md-create', label: 'Modifier'},
    {field: 'delete_uri', icon: 'md-trash', label: 'Supprimer'},
];

function actionsFormatter(cell){
    const data = cell.getRow().getData();
    return '<div class="user-actions">' + USER_ACTIONS
        .filter(action => data[action.field])
        .map(action => displayAction(action, data[action.field]))
        .join('') + '</div>';
}

function displayAction(action, uri){
    const icon = `<img src="/static/img/icon/ionicon/${action.icon}.svg" alt="${escapeValue(action.label)}">`;
    if(action.method !== 'POST')
        return `<a href="${escapeValue(uri)}" title="${escapeValue(action.label)}">${icon}</a>`;
    return `<form action="${escapeValue(uri)}" method="POST">`
        + `<input type="hidden" name="csrf_token" value="${escapeValue(window.csrfToken)}">`
        + `<button type="submit" title="${escapeValue(action.label)}">${icon}</button></form>`;
}

function tagsFormatter(cell){
    if(!cell.getValue().length)
        return '';
    return `<ul class="user-tags">${cell.getValue().map(displayTag).join('')}</ul>`;
}

// Lists the collapsed columns under each row, leaving out those without value
// (no badge, no Loxya status): with none left, Tabulator hides the whole block.
// Called by Tabulator with its responsive layout module as `this`.
function collapsedColumnsFormatter(data){
    return this.formatCollapsedData(data.filter(item => item.value !== ''));
}

// Tabulator inserts formatter output and select labels as HTML: activity names
// are editable by supervisors, so every value must be escaped.
function escapeValue(value){
    return escapeHTML(String(value ?? ''));
}

// Tabulator also copies the returned label into the filter input once chosen:
// escaping "<" alone prevents any tag while keeping "&" or "'" readable there.
function escapeListItem(value, label){
    return String(label ?? '').replace(/</g, '&lt;');
}

// Displays a role or a badge: its name, then its activity if any.
function displayTag(tag){
    const activity = tag.activity_type ? ` <span class="user-tag-activity">${escapeValue(tag.activity_type.name)}</span>` : '';
    return `<li><span class="user-tag-name">${escapeValue(tag.name)}</span>${activity}</li>`;
}

// Tabulator keeps row heights when a resize collapses or expands columns (e.g.
// when a phone is rotated), which cuts multi-line cells: re-render the rows
// once the resize is over.
function redrawRowsOnResize(table){
    let timer;
    window.addEventListener('resize', () => {
        clearTimeout(timer);
        timer = setTimeout(() => table.redraw(true), 200);
    });
}

var table;
window.onload = function(){
    table = new Tabulator("#users-table",
        {
          ajaxURL: '/api/users/',
          ajaxSorting:true,
          ajaxFiltering:true,
          layout:"fitColumns",

          pagination : 'remote',
          paginationSize : 50,
          paginationSizeSelector:[50, 100, 200],

          headerFilterPlaceholder: "Filtrer…",
          // On narrow screens, the columns that do not fit are listed under each row.
          responsiveLayout: "collapse",
          responsiveLayoutCollapseFormatter: collapsedColumnsFormatter,

          columns:[
            {title:"Nom", field:"last_name", headerFilter:"input", minWidth: 100, responsive: 0, widthGrow:2, formatter:"link", formatterParams:{urlField:"profile_uri"}},
            {title:"Prénom", field:"first_name", headerFilter:"input", minWidth: 100, widthGrow:2, formatter:"link", formatterParams:{urlField:"profile_uri"}},
            {title:"Email", field:"mail", headerFilter:"input", minWidth: 150, widthGrow:3, formatter:"link", formatterParams:{urlField:"profile_uri"}, tooltip: true, responsive: 2},
            {title:"Actif", field:"enabled", formatter:"tickCross", width: 80, hozAlign: "center", responsive: 3},
            {title:"Rôles", field:"roles", headerFilter: "select", headerFilterParams: {values: filters, listItemFormatter: escapeListItem}, formatter: tagsFormatter, variableHeight: true, headerSort:false, minWidth: 150, widthGrow:3, responsive: 1},
            {title:"Badges", field:"badges", headerFilter: "select", headerFilterParams: {values: filters_badge, listItemFormatter: escapeListItem}, formatter: tagsFormatter, variableHeight: true, headerSort:false, minWidth: 150, widthGrow:3, responsive: 2},
            // Only on deployments that enable the Loxya integration.
            ...(window.loxyaEnabled ? [
              {title:"Loxya", field:"loxya_active", formatter:"tickCross", formatterParams:{allowEmpty:true}, width: 90, hozAlign: "center", responsive: 3, tooltip:function(cell){ const d = cell.getRow().getData().loxya_synced_at; return d ? "Synchronisé le " + d : "Jamais synchronisé"; }},
            ] : []),
            // About 29 px per action (icon and padding), 30 px of cell padding and
            // 15 px that Tabulator may take back (widthShrink): its "fitColumns"
            // layout overflows by a few pixels when a column reaches its minWidth.
            {title:"Actions", formatter: actionsFormatter, cssClass: "user-actions-cell", width: window.loxyaEnabled ? 190 : 160, widthShrink: 1, headerSort:false, resizable: false, responsive: 0},
            ],

            locale:true,
            langs:{
                "fr-fr":{
                    "ajax":{
                        "loading":"Chargement", //ajax loader text
                        "error":"Erreur", //ajax error text
                    },
                    "pagination":{
                        "page_size":"Adhérents par page", //label for the page size select element
                        "first":"Début", //text for the first page button
                        "first_title":"Première Page", //tooltip text for the first page button
                        "last":"Fin",
                        "last_title":"Dernière Page",
                        "prev":"Précédente",
                        "prev_title":"Page Précédente",
                        "next":"Suivante",
                        "next_title":"Page Suivante",
                    }
                }
            },
});
    bindScrollToTopOnPageChange(table);
    redrawRowsOnResize(table);
    console.log("Fin du chargement du tableau");
}

function exportXLXS(element){
    allFilters = table.getFilters(true);
    filter = allFilters.filter(function(f){ return f['field'] == 'roles' });

    if(filter[0]['value'] == undefined)
        alert('Vous devez sélectionner un filtre pour pouvoir exporter les rôles.');
    else
        document.location = element.href + filter[0]['value'];

    return false;
}

function doExport(){
    const data = new FormData();
    data.append('csrf_token', window.csrfToken);
    const allFilters = table.getFilters(true);
    allFilters.forEach((filter, index) => {
        data.append(`filters[${index}][field]`, filter.field);
        data.append(`filters[${index}][value]`, filter.value);
    });

    fetch('/administration/users/export', {
        method: 'POST',
        body: data,
    }).then(response => {
        if (!response.ok) {
            throw new Error('Erreur serveur');
        }
        const filename = response.headers.get('Content-Disposition')
            ?.split('filename=')[1]?.replace(/"/g, '') || 'export.xlsx';
        return response.blob().then(blob => ({ blob, filename }));
    }).then(({ blob, filename }) => {
        const url = window.URL.createObjectURL(blob);
        const link = document.createElement('a');
        link.href = url;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
        window.URL.revokeObjectURL(url);
    }).catch(error => {
        alert('Erreur lors de l\'export: ' + error.message);
    });
}

function exportSearchXLXS(){
    const allFilters = table.getFilters(true);

    if (allFilters.length === 0) {
        const modal = document.getElementById('export-confirm-modal');
        const message = document.getElementById('export-confirm-message');
        const btnCancel = document.getElementById('export-confirm-cancel');
        const btnProceed = document.getElementById('export-confirm-proceed');

        message.textContent = 'Aucun filtre actif. Tous les utilisateurs seront exportés. Continuer ?';
        modal.classList.add('display-flex');
        modal.classList.remove('display-none');

        const closeModalAndCleanup = () => {
            modal.classList.add('display-none');
            modal.classList.remove('display-flex');
            btnCancel.removeEventListener('click', handleCancel);
            btnProceed.removeEventListener('click', handleProceed);
        };

        const handleCancel = () => {
            closeModalAndCleanup();
        };

        const handleProceed = () => {
            closeModalAndCleanup();
            doExport();
        };

        btnCancel.addEventListener('click', handleCancel);
        btnProceed.addEventListener('click', handleProceed);
    } else {
        doExport();
    }

    return false;
}
