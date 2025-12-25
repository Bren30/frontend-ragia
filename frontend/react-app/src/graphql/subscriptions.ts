/* tslint:disable */
/* eslint-disable */
// this is an auto generated file. This will be overwritten

export const RECEIVE_MESSAGES = /* GraphQL */ `
  subscription ReceiveMessages($session_id: ID!) {
    receiveMessages(session_id: $session_id) {
      session_id
      role
      content
      chunk_id
      created_at
      done
    }
  }
`;
