from app.services.llm_provider import get_llm
from app.services.prompt_provider import get_prompt, chat_bot_prompt
from app.services.page_index import get_document_tree, compress, find_nodes_by_ids
from app.core.logger import logger
import json
import re

llm = get_llm()
prompt = get_prompt()
chat_prompt = chat_bot_prompt()

doc_id = "pi-cmp8idivp000801qzn7qtc5ft"  # Example document ID


def extract_json(text: str):

    if not text:
        raise ValueError("Empty LLM response")

    text = text.strip()

    # Remove markdown fences
    text = re.sub(r"^```json", "", text)
    text = re.sub(r"^```", "", text)
    text = re.sub(r"```$", "", text)

    # Extract JSON object
    match = re.search(r"\{.*\}", text, re.DOTALL)

    if not match:
        raise ValueError(f"No JSON found in response: {text}")

    return json.loads(match.group(0))
def _preview_payload(payload, limit: int = 1500) -> str:
    try:
        text = json.dumps(payload, indent=2, default=str)
    except Exception:
        text = str(payload)
    return text[:limit]


def _extract_tree_nodes(tree: dict) -> list:
    if not isinstance(tree, dict):
        logger.info(
            "Tree response is not a dict. response_type=%s", type(tree).__name__
        )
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

    # Step 1: Get document tree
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
        raise ValueError("Document tree is empty")

    compressed_tree_json = json.dumps(
        compressed_tree, separators=(",", ":"), ensure_ascii=False
    )

    # Step 2: Ask LLM to find relevant nodes
    formatted_messages = prompt.format_messages(
        query=query,
        compressed_tree=compressed_tree_json,
    )

    response = await llm.ainvoke(formatted_messages)

    try:

        llm_output = response.content

        if isinstance(llm_output, list):
            llm_output = "".join(
                part.get("text", "") if isinstance(part, dict) else str(part)
                for part in llm_output
            )

        output_json = extract_json(llm_output)

        node_list = output_json.get("node_list", [])

        thinking = output_json.get("thinking", "")

        # Step 3: Generate context
        final_answer = await Generate_answer(
            node=nodes,
            node_list=node_list,
            thinking=thinking,
        )

        # Step 4: Generate final answer
        formatted_chat_prompt = chat_prompt.format_messages(
            final_context=final_answer["context"],
            question=query,
        )

        final_response = await llm.ainvoke(formatted_chat_prompt)

        return {
            "answer": final_response.content,
            "node_list": node_list,
            "thinking": thinking,
        }

    except Exception as e:
        logger.error(f"Failed to parse LLM response: {e}")

        raise ValueError(f"Failed to parse LLM response: {e}")


async def Generate_answer(node, node_list, thinking):

    matched_node = find_nodes_by_ids(node, node_list)

    if not matched_node:
        return {
            "context": "",
            "node_list": node_list,
        }

    context_chunks = []

    for item in matched_node:

        title = item.get("title", "No Title")

        content = item.get("text", "No Content")

        chunk = f"""
Title: {title}

Content:
{content}
"""

        context_chunks.append(chunk)

    context = "\n\n".join(context_chunks)
    print("Generated context for final answer:\n", context)
    return {
        "context": context,
        "node_list": node_list,
    }
