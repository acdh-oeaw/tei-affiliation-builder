# import packages
import logging  # for logging
import pprint  # TODO: for data pretty printing (DEBUG)
from pathlib import Path  # for filepath operations

import matplotlib.pyplot as plt  # TODO: for tentative visualization (DEBUG)
import networkx as nx  # for network creation
from lxml import etree  # for XML parsing

# TODO: rework logger
# set default through config file (read by main function) -> can be overwritten,
# see xdg standard for where config files are located;
# perhaps add verbose parameter in main function
logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s\n')  # TODO
logger = logging.getLogger(__name__)  # initiate logger instance

# constants
XML_DIR = "../../../Sandbox/some-xml-folder"  # TODO: will be build() param
NS = {"tei": "http://www.tei-c.org/ns/1.0"}

# create empty graph
G = nx.Graph()

# get Path object from filepath
xml_dir_path = Path(XML_DIR)

# check XML directory path; see https://docs.python.org/3/library/pathlib.html#pathlib.Path.is_dir
if xml_dir_path.is_dir():
    logger.info(f"Directory {xml_dir_path.resolve()} found") 
else:
    raise FileNotFoundError(f"Filepath {xml_dir_path} is invalid, inaccessible, missing, or points to something other than a directory")  # TODO: rework exception raising

# create empty dictionary as temporary storage for event data
event_dict = {}

# loop through files
for file in xml_dir_path.iterdir(): # REQUIRE: one flat folder containing XMLs (among other regular files); see https://docs.python.org/3/library/pathlib.html#pathlib.Path.iterdir

    if not file.is_file:  # check if path leads to regular file; see https://docs.python.org/3/library/pathlib.html#pathlib.Path.is_file
        raise FileNotFoundError(f"Filepath {xml_dir_path/file} is invalid, inaccessible or missing, or if it points to something other than a regular file")  # TODO: rework exception raising

    elif file.suffix != ".xml":  # check if path leads to XML file
        logger.info(f"{file} does not point to an XML file, skipping ...")  # TODO
        continue  # skip

    elif file.is_file() and file.suffix == ".xml":

        with open(file, "r") as xml_file:  # open(file, mode='r', buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None)

            logger.info(f"Parsing XML file at {file}")  # TODO
            root = etree.parse(xml_file)  # parse XML file; raises IOError if unreadable; raises error.XMLSyntaxError if not well-formed

        # find events within listEvents

        event_list = root.xpath("//tei:listEvent/tei:event", namespaces=NS)  # target all events within all listEvents, all events are taken to be relevant

        if event_list:
            print(f"TEI event elements within listEvent detected: {event_list}")
        else:
            print("No TEI event elements within listEvent detected")

        # recursive function to traverse XML tree from listEvent downward

        def build_dict(target_dict, elements):  # pass currently to be filled (child-)dictionary; pass list of sibling LXML element objects to be processed

            # remove bracketed namespace URI of type "{http://www.tei-c.org/ns/1.0}persName"
            for element in elements:
                element.tag = etree.QName(element).localname  # lxml method for doing so

                # get rid of XML attribute namespace, adapting solution from this source:
                # Source - https://stackoverflow.com/a/51972010
                # Posted by SergiyKolesnikov, modified by community. See post 'Timeline' for change history
                # Retrieved 2026-12-16, License - CC BY-SA 4.0
                for attr_name in element.attrib:
                    local_attr_name = etree.QName(attr_name).localname
                    if attr_name != local_attr_name:
                        attr_value = element.attrib[attr_name]
                        del element.attrib[attr_name]
                        element.attrib[local_attr_name] = attr_value


            # list and iterator for handling multiple elements with same tags
            tags_list = [element.tag for element in elements]
            i = 0
            
            for element in elements:

                child_elements = list(element.iterchildren(tag=etree.Element))  # get list of direct child elements (only true elements); filter out comments

    # | the event_dict is intended to represent the XML tree as faithfully as possible, while handling the big
    # | XML-dict difference, namely allowing/disallowing multiple identical strings at same hierarchical level!
    # | still unclear where and when to test whether required attributes (xml:id, sameAs) are present ...

                if element.tag == "event":
                    try:
                        element_name = element.attrib["id"]  # replace non-unique element name with xml:id; i.e. require xml:id on event
                    except:  # catch KeyError
                        print(f"no xml:id on event element {element} found")
                        continue
                
                # elif element.tag == "{http://www.tei-c.org/ns/1.0}person" or element.tag == "{http://www.tei-c.org/ns/1.0}org" or element.tag == "{http://www.tei-c.org/ns/1.0}object":
                #     try:
                #         element_name = element.attrib["sameAs"]
                #     except:  # catch KeyError
                #         print(f"no sameAs on event element {element} found")
                #         continue
                    
                elif tags_list.count(element.tag) > 1:
                    i += 1

                    

                    element_name = f"{element.tag}-{i}"  # this addresses a mojor difference between XML and dict

                    print(f"DEBUG:::::::{element_name}")

                else:
                    element_name = element.tag

                if child_elements or element.attrib:
            
                    nested_dict = {}

                    if element.attrib:

                        target_dict[element_name] = nested_dict
                        for attribute in element.attrib:
                            nested_dict[attribute] = element.attrib[attribute]  # populate nested dictionary with attributes; leave recursion if there are no child elements

                        if (not child_elements) and element.text:
                            nested_dict["content"] = element.text

                    if child_elements:

                        # open nested dictionary and pass into recursion to be populated at deeper level
                        target_dict[element_name] = nested_dict  # strictly speaking redundant; must remain in sync with same line further above
                        build_dict(nested_dict, child_elements)

                else:
                    target_dict[element_name] = element.text  # leave recursion for elements without attributes or child elements


        build_dict(event_dict, event_list)  # first call: pass top-level dictionary and listEvent
            

pprint.pp(event_dict, width=150, expand=True, sort_dicts=True)  # expand param requires Python 3.15

# adding events as bipartite-0 nodes

for event_key, event_value in event_dict.items():
    event_attrib_dict = {}
    try:
        G.add_node(event_value["id"], bipartite=0)
    except:
        print("no xml:id on event found")  # this should be caught earlier; at this point there must be an xml:id
        continue

    # adding persons/organizations/objects as bipartite-1 nodes
    
    def build_from_dict(higher_key, source_dict):

        for key, value in source_dict.items():

            # person/org/object tags are necessarily always keys to sub-dictionaries, because at the very least a sameAs attrib is expected

            if key.startswith("person") or key.startswith("org") or key.startswith("object"):

                entity_attrib_dict = {}

                try:
                    G.add_node(value["sameAs"], bipartite=1)
                    G.add_edge(event_value["id"], value["sameAs"])

                    for pers_key, pers_value in value.items():

                        if not isinstance(pers_value, dict):
                            entity_attrib_dict[pers_key] = pers_value

                        elif isinstance(pers_value, dict):  # eg persName (with forename and surname children)


                            def recurs_down_entity(key_above, lower_entity_dict):

                                for lower_entity_key, lower_entity_value in lower_entity_dict.items():

                                    if not isinstance(lower_entity_value, dict):

                                        lower_entity_key_full_name = f"{key_above}-{lower_entity_key}"

                                        entity_attrib_dict[lower_entity_key_full_name] = lower_entity_value

                                    if isinstance(lower_entity_value, dict):

                                        recurs_down_entity(lower_entity_key, lower_entity_value)


                            recurs_down_entity(pers_key, pers_value)



                    G.nodes[value["sameAs"]].update(entity_attrib_dict)  # add attributes from dict to entity node


                
                except:
                    print("no sameAs on person/org/object found")  # catch much earlier; at this point there must be sameAs

            else:

                # this branch already gets rid of keys of dictionaries - in order to flatten into one-layer dictionary of attributes,

                if source_dict != event_value:
                    lower_key_name = f"{higher_key}-{key}"  # this attaches the name of the parent element to the name of the child element, so that the original hierarchy is mapped to the flat attrib dict via naming
                else:
                    lower_key_name = key # remove event name from hierarchy-to-name mapping to avoid redundancy

                if not isinstance(value, dict):

                    event_attrib_dict[lower_key_name] = value

                    G.nodes[event_value["id"]].update(event_attrib_dict)  # add attributes from dict to event node

                elif isinstance(value, dict):  # this skips the listPerson level

                    build_from_dict(lower_key_name, value)


    build_from_dict(event_key, event_value)
                        


print(f"\n\n>>>> {G}")

events = []
entities = []

for node, d in G.nodes(data=True):
    if d["bipartite"] == 0:

        print(f"\n{node} is in node set 0")
        pprint.pp(d, width=150, expand=True, sort_dicts=True)
        events.append(node)


    elif d["bipartite"] == 1:

        print(f"\n{node} is in node set 1")
        pprint.pp(d, width=150, expand=True, sort_dicts=True)
        entities.append(node)

for n, m in G.edges():
    print(f"edge {n}-{m}")


if nx.is_bipartite(G):
    print("valid")



pos = nx.bipartite_layout(G, entities)
plt.figure()
nx.draw(G, pos, node_size=40, node_color=["C0" if n in entities else "C1" for n in G.nodes()], edge_color="gray", alpha=0.4, with_labels=False)
plt.show()
