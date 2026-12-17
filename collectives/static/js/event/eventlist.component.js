import EventListItem from './eventlist-item.component.js'
import EventListFilters from './eventlist-filters.component.js'
import { getEvents } from '../api.js'
import moment from 'moment'
import EventListSkeleton from './eventlist-skeleton.component.js'

const { ref, watch, reactive, inject, nextTick, onMounted, useTemplateRef } = Vue

export default {
    setup() {
        // Compute Starting Page
        const pageNumberRegex = /#(\d+)/;
        const pageNumberMatch = window.location.hash.match(pageNumberRegex)
        const startingPage = pageNumberMatch && pageNumberMatch[1] ? Number(pageNumberMatch[1]) : 1

        const config = inject('config')
        const loading = ref(false)
        const events = ref([])
        const eventCount = ref(0)
        const eventlistRefEl = useTemplateRef('eventlist')
        const eventsRefEl = useTemplateRef('eventsTop')
        // Event to keep at the same place on screen after the next load: { id, top }
        let scrollAnchor = null

        const eventParams = reactive({
            page: startingPage,
            pageSize: 25,
            first: (startingPage - 1) * 25 + 1,
        })

        const eventFilters = reactive({
            activities: localStorage.getItem('eventlist-filters') ? JSON.parse(localStorage.getItem('eventlist-filters')).activities || [] : [],
            eventTypes: localStorage.getItem('eventlist-filters') ? JSON.parse(localStorage.getItem('eventlist-filters')).eventTypes || [] : [],
            eventTags: localStorage.getItem('eventlist-filters') ? JSON.parse(localStorage.getItem('eventlist-filters')).eventTags || [] : [],
            date: null,
            title: null,
            leader: null,
            displayCancelled: localStorage.getItem('eventlist-filters') ? JSON.parse(localStorage.getItem('eventlist-filters')).displayCancelled : false
        })

        function saveFiltersToLocalStorage() {
            localStorage.setItem('eventlist-filters', JSON.stringify(eventFilters))
        }
        watch(eventFilters, (filters) => saveFiltersToLocalStorage(filters))


        function groupByDate(events) {
            return events.reduce((acc, event) => {
                const date = moment(event.start).format("dddd Do MMMM YYYY")
                if (!acc[date]) acc[date] = []
                acc[date].push(event)
                return acc
            }, {})
        }

        async function loadEvents(params, filters) {
            const requestId = ++lastRequestId
            const { data } = await getEvents(params, filters)
            // Ignore a response that arrives after a more recent request was sent
            if (requestId !== lastRequestId) return
            events.value = groupByDate(data.data)
            // TODO Improve API
            eventCount.value = data.last_page * params.pageSize
            loading.value = false
            await nextTick()
            restoreScrollAnchor()
        }

        /**
         * Watch for changes in eventParams and eventFilters
         * Set Loaders and request the events for the given parameters and filters.
         * Text criteria are debounced, so that typing a title or a leader name
         * sends a single request once the user pauses. Other changes (page,
         * filters) are requested at once.
         */
        let lastRequestId = 0
        let debounceTimer = null
        let lastText = null
        watch([eventParams, eventFilters], ([params, filters]) => {
            loading.value = true
            clearTimeout(debounceTimer)
            const text = JSON.stringify([filters.title, filters.leader])
            const typing = lastText !== null && text !== lastText
            lastText = text
            if (typing) debounceTimer = setTimeout(() => loadEvents(params, filters), 300)
            else loadEvents(params, filters)
        }, { immediate: true })



        function setPaginator(pageState) {
            const pageNumber = pageState.page + 1
            if (pageState.rows !== eventParams.pageSize) {
                saveScrollAnchor()
            }
            eventParams.page = pageNumber
            eventParams.pageSize = pageState.rows
            eventParams.first = pageState.page * pageState.rows + 1
            history.pushState(null, null, '#' + pageNumber);
            // The paginator is at the bottom of the list: show the new page from its top,
            // unless an event has to stay in place
            if (scrollAnchor) return
            gotoFirstEvent()
        }

        function findEventElement(eventId) {
            return eventlistRefEl.value.querySelector('[data-event-id="' + eventId + '"]')
        }

        /**
         * Remember the position on screen of the last event of the current page, so
         * that reading can go on from there when the number of events per page changes
         */
        function saveScrollAnchor() {
            const lastEvent = Object.values(events.value).flat().at(-1)
            const element = lastEvent && findEventElement(lastEvent.id)
            if (!element) return
            scrollAnchor = { id: lastEvent.id, top: element.getBoundingClientRect().top }
        }

        /**
         * Put the remembered event back where it was on screen. Go to the top of
         * the list if it is not in the new page.
         */
        function restoreScrollAnchor() {
            if (!scrollAnchor) return
            const { id, top } = scrollAnchor
            scrollAnchor = null
            const element = findEventElement(id)
            if (!element) return gotoFirstEvent()
            window.scrollBy(0, element.getBoundingClientRect().top - top)
        }

        /**
         * Smooth scroll to the first event, below the banner message and the filters
         */
        function gotoFirstEvent() {
            eventsRefEl.value.scrollIntoView({ behavior: 'smooth' })
        }

        /**
         * Smooth scroll to the top of the event list
         */
        function gotoEvents() {
            eventlistRefEl.value.scrollIntoView({ behavior: 'smooth' })
        }

        onMounted(() => {
            gotoEvents()
        })

        const formatDate = (date) => moment(date).format('dddd D MMMM')

        return {
            events,
            config,
            formatDate,
            IsLoading: () => loading.value,
            eventParams,
            eventFilters,
            eventCount,
            setPaginator,
            gotoEvents,
        }
    },
    components: {
        EventListItem,
        EventListFilters,
        EventListSkeleton
    },
    template: `
        <div id="cover">
            <div>
                <img
                    :src="config.siteParams.coverLogo"
                    class="motto"
                    alt="L'esprit club alpin"
                />
                <br />
                <img
                    :src="config.siteParams.arrowDown"
                    class="arrow"
                    alt="Aller à la liste des événements"
                    @click="gotoEvents()"
                />
            </div>
        </div>
        <div ref="eventlist" id="eventlist" class="page-content">
            <div id="banner-message" v-if="config.siteParams.bannerMessage">
                <h5 class="heading-1">Message important</h5>
                <div v-html="config.siteParams.bannerMessage" />
            </div>
            <section id="club-announcements" v-if="config.announcements.length" aria-labelledby="club-announcements-title">
                <h5 id="club-announcements-title" class="heading-1">À la une : annonces du club</h5>
                <ul>
                    <li v-for="announcement in config.announcements" :key="announcement.url">
                        <a :href="announcement.url">{{ announcement.title }}</a>
                        <span class="club-announcements-details">
                            {{ formatDate(announcement.start) }} ·
                            {{ announcement.free_slots }} place{{ announcement.free_slots > 1 ? 's' : '' }} disponible{{ announcement.free_slots > 1 ? 's' : '' }}
                        </span>
                    </li>
                </ul>
            </section>
            <div class="collectives-list">

                <EventListFilters v-bind:filters="eventFilters"/>

                <div ref="eventsTop" class="collectives-list--events">
                    <template v-if="IsLoading()">
                        <EventListSkeleton v-for="n in 5" v-bind:eventItem="null" :key="n"/>
                    </template>


                    <Accordion v-if="!IsLoading()" multiple :value="Object.keys(events)">
                        <AccordionPanel :value="date" header="Header" toggleable v-for="(dateEvents, date) in events">
                            <AccordionHeader>
                                {{ date }}
                            </AccordionHeader>
                            <AccordionContent>
                                <EventListItem v-for="eventItem in dateEvents" v-bind:eventItem="eventItem" :key="eventItem.id" :data-event-id="eventItem.id"/>
                            </AccordionContent>
                        </AccordionPanel>
                    </Accordion>
                </div>

                <Paginator 
                    @page="setPaginator"
                    :first="eventParams.first"
                    :totalRecords="eventCount" 
                    :rows="eventParams.pageSize" 
                    :rowsPerPageOptions="[25, 50, 100]"
                ></Paginator>

            </div>
        </div>
    `,
}