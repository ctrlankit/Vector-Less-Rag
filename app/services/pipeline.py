from app.services.llm_provider import get_llm
from app.services.prompt_provider import get_prompt
from app.services.page_index import get_document_tree, compress
from app.core.logger import logger
import json

llm = get_llm()
prompt = get_prompt()

doc_id = "pi-cmp8idivp000801qzn7qtc5ft"  # Example document ID


def _preview_payload(payload, limit: int = 1500) -> str:
    try:
        text = json.dumps(payload, indent=2, default=str)
    except Exception:
        text = str(payload)
    return text[:limit]


def _extract_tree_nodes(tree: dict) -> list:
    if not isinstance(tree, dict):
        logger.info("Tree response is not a dict. response_type=%s", type(tree).__name__)
        return []

    if isinstance(tree.get("nodes"), list):
        logger.info("Tree nodes found at top-level key: nodes")
        return tree["nodes"]

    if isinstance(tree.get("result"), list):
        logger.info("Tree nodes found at top-level key: result")
        return tree["result"]

    nested_tree = tree.get("tree")
    if isinstance(nested_tree, dict) and isinstance(nested_tree.get("nodes"), list):
        logger.info("Tree nodes found at nested key: tree.nodes")
        return nested_tree["nodes"]

    data = tree.get("data")
    if isinstance(data, dict) and isinstance(data.get("nodes"), list):
        logger.info("Tree nodes found at nested key: data.nodes")
        return data["nodes"]

    logger.warning(
        "Unable to find nodes in tree response. top_level_keys=%s payload_preview=%s",
        list(tree.keys()),
        _preview_payload(tree),
    )
    return []


async def pipeline(query, doc_id=doc_id):
    # Step 1: Get document tree and compress it
    tree = await get_document_tree(doc_id)
    logger.info(
        "Raw tree response for doc_id=%s: response_type=%s payload_preview=%s",
        doc_id,
        type(tree).__name__,
        _preview_payload(tree),
    )
    nodes = _extract_tree_nodes(tree)
    logger.info(
        "Tree fetch result for doc_id=%s: top_level_keys=%s, node_count=%s",
        doc_id,
        list(tree.keys()) if isinstance(tree, dict) else type(tree).__name__,
        len(nodes),
    )
    compressed_tree = compress(nodes)

    if not compressed_tree:
        raise ValueError(
            "Document tree is empty or not in the expected format. "
            "Check the PageIndex tree response shape in the logs."
        )

    compressed_tree_json = json.dumps(compressed_tree, indent=2)

    # Step 2: Create prompt with query and compressed tree
    prompt_input = {
        "query": query,
        "compressed_tree": compressed_tree_json,
    }
    formatted_messages = prompt.format_messages(**prompt_input)

    # Step 3: Get LLM response
    response = await llm.ainvoke(formatted_messages)

    # Step 4: Parse LLM response to extract node IDs
    try:
        llm_output = response.content
        if isinstance(llm_output, list):
            llm_output = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in llm_output
            )
        output_json = json.loads(llm_output)
        node_list = output_json.get("node_list", [])
        thinking = output_json.get("thinking", "")
        return {
            "node_list": node_list,
            "thinking": thinking,
        }
    except Exception as e:
        logger.error(f"Failed to parse LLM response: {e}")
        raise ValueError(f"Failed to parse LLM response: {e}")
